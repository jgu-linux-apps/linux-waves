"""FRN account: log in to an FRN server and net, or register a free account first.

Nothing is sent before the user clicks: the login button sends the account to the chosen FRN server only;
the registration page shows exactly which fields go to which FRN system manager, and sends them only on
"Send registration". The password is kept in the GNOME keyring if the user wants, never in a file."""
from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING

import gi

gi.require_version("Adw", "1")
gi.require_version("Gtk", "4.0")
from gi.repository import Adw, Gtk  # noqa: E402

from core.i18n import N_, _  # noqa: E402
from core.models import VoiceServer  # noqa: E402
from modules.world_ptt import frn_proto as fp  # noqa: E402

if TYPE_CHECKING:
    from app.context import AppContext

FIELD_LABELS = {"email": N_("E-mail"), "name": N_("Operator name"), "band": N_("Station type"),
                "description": N_("Description"), "country": N_("Country"), "city": N_("City (district optional)")}
PROBLEM_TEXT = {"email": N_("Enter a valid e-mail address."), "password": N_("Enter the FRN password from the e-mail."),
                "name": N_("Enter your name or call sign."), "country": N_("Enter your country."),
                "callsign": N_("A new FRN account needs a call sign in capital letters, at least two characters "
                               "(for example SP2ABC; without a licence a nickname such as JAN)."),
                "name_case": N_("Name: letters and digits only; each word starts with a capital letter and goes "
                                "on in lower case (for example Jan)."),
                "city": N_("Enter your city, for example “Gdynia” or “Kraków - Nowa Huta”.")}


class FrnDialog(Adw.Dialog):
    def __init__(self, ctx: "AppContext", server: VoiceServer,
                 on_connect: Callable[[VoiceServer, fp.FrnAccount, bool], None]) -> None:
        super().__init__(title=_("FRN account"), content_width=520, content_height=640)
        self.ctx = ctx
        self.server = server
        self._on_connect = on_connect
        acc = ctx.frn_account()

        view = Adw.ToolbarView()
        header = Adw.HeaderBar()
        self.stack = Adw.ViewStack()
        switcher = Adw.ViewSwitcher(stack=self.stack, policy=Adw.ViewSwitcherPolicy.WIDE)
        header.set_title_widget(switcher)
        view.add_top_bar(header)
        view.set_content(self.stack)
        self.set_child(view)

        # ---------------------------------------------------------------- login page
        login = Adw.PreferencesPage()
        intro = Adw.PreferencesGroup(
            title=server.title,
            description=_("FRN server {host}, net “{net}”. FRN is a network of radio gateways: what you say can "
                          "go on air. You need a free FRN account (one per e-mail address).").format(
                host=server.address, net=server.net))
        login.add(intro)
        grp = Adw.PreferencesGroup(title=_("Your FRN account"))
        self.email = Adw.EntryRow(title=_("E-mail"), text=acc.email)
        self.password = Adw.PasswordEntryRow(title=_("FRN password (from the e-mail)"), text=acc.password)
        self.callsign = Adw.EntryRow(title=_("Call sign (required for a new account)"), text=acc.callsign)
        self.name = Adw.EntryRow(title=_("Name"), text=acc.name)
        self.country = Adw.EntryRow(title=_("Country"), text=acc.country)
        self.city = Adw.EntryRow(title=_("City (district optional)"), text=acc.city)
        for row in (self.email, self.password, self.callsign, self.name, self.country, self.city):
            grp.add(row)
        self.remember = Adw.SwitchRow(title=_("Remember the password"),
                                      subtitle=_("Kept in the GNOME keyring, never in a file."),
                                      active=bool(acc.password))
        if ctx.keyring is None or not getattr(ctx.keyring, "available", False):
            self.remember.set_sensitive(False)
            self.remember.set_active(False)
            self.remember.set_subtitle(_("The keyring is not available: you will type the password each time."))
        grp.add(self.remember)
        login.add(grp)
        bottom = Adw.PreferencesGroup()
        self.login_status = Gtk.Label(wrap=True, xalign=0, css_classes=["dim-label"])
        bottom.add(self.login_status)
        self.connect_btn = Gtk.Button(label=_("Log in and listen"), css_classes=["suggested-action", "pill"],
                                      halign=Gtk.Align.CENTER, margin_top=8)
        self.connect_btn.connect("clicked", self._login)
        bottom.add(self.connect_btn)
        login.add(bottom)
        self.stack.add_titled_with_icon(login, "login", _("Log in"), "system-users-symbolic")

        # ---------------------------------------------------------------- registration page
        reg = Adw.PreferencesPage()
        from modules.world_ptt.frn import DEFAULT_SYSMAN
        self.sysman = DEFAULT_SYSMAN
        rg = Adw.PreferencesGroup(
            title=_("New FRN account"),
            description=_("Fill in your details, then check below what will be sent. The FRN system manager "
                          "e-mails you the password. Note: FRN servers belong to different account systems; if "
                          "the login is refused, ask the server's operator where to register."))
        # Own editable rows (a widget can have only one parent), kept in step with the login page rows.
        self.reg_email = Adw.EntryRow(title=_("E-mail"), text=acc.email)
        self.reg_callsign = Adw.EntryRow(title=_("Call sign (required for a new account)"), text=acc.callsign)
        self.reg_name = Adw.EntryRow(title=_("Name"), text=acc.name)
        self.reg_country = Adw.EntryRow(title=_("Country"), text=acc.country)
        self.reg_city = Adw.EntryRow(title=_("City (district optional)"), text=acc.city)
        self._syncing = False
        self._uppering = False
        for row in (self.callsign, self.reg_callsign):    # FRN call signs are capitals only: type them that way
            row.set_text(row.get_text().upper())
            row.connect("changed", self._upper_callsign)
        for a, b in ((self.email, self.reg_email), (self.callsign, self.reg_callsign), (self.name, self.reg_name),
                     (self.country, self.reg_country), (self.city, self.reg_city)):
            rg.add(b)
            a.connect("changed", self._mirror, b)
            b.connect("changed", self._mirror, a)
        reg.add(rg)
        self.preview = Adw.PreferencesGroup(
            title=_("Will be sent to {host} (port {port})").format(host=self.sysman[0], port=self.sysman[1]))
        reg.add(self.preview)
        self._preview_rows: list[Adw.ActionRow] = []
        rb = Adw.PreferencesGroup()
        self.reg_status = Gtk.Label(wrap=True, xalign=0, css_classes=["dim-label"])
        rb.add(self.reg_status)
        self.register_btn = Gtk.Button(label=_("Send registration"), css_classes=["pill"],
                                       halign=Gtk.Align.CENTER, margin_top=8)
        self.register_btn.connect("clicked", self._register)
        rb.add(self.register_btn)
        reg.add(rb)
        self.stack.add_titled_with_icon(reg, "register", _("Register"), "list-add-symbolic")
        self.stack.connect("notify::visible-child-name", lambda *_a: self._refresh_preview())
        for row in (self.email, self.callsign, self.name, self.country, self.city):
            row.connect("changed", lambda *_a: self._refresh_preview())
        self._refresh_preview()

    # ------------------------------------------------------------------ helpers
    def _upper_callsign(self, row: Adw.EntryRow) -> None:
        text = row.get_text()
        if self._uppering or text == text.upper() or len(text.upper()) != len(text):
            return
        pos = row.get_position()
        self._uppering = True
        try:
            row.set_text(text.upper())
            row.set_position(pos)
        finally:
            self._uppering = False

    def _mirror(self, src: Adw.EntryRow, dst: Adw.EntryRow) -> None:
        if self._syncing or dst.get_text() == src.get_text():
            return
        self._syncing = True
        try:
            dst.set_text(src.get_text())
        finally:
            self._syncing = False

    def account(self) -> fp.FrnAccount:
        return fp.FrnAccount(self.email.get_text().strip(), self.password.get_text(),
                             self.callsign.get_text().strip(), self.name.get_text().strip(),
                             self.country.get_text().strip(), self.city.get_text().strip())

    @staticmethod
    def _problems_text(problems: list[str]) -> str:
        return " ".join(_(PROBLEM_TEXT[p]) for p in problems)

    def _refresh_preview(self) -> None:
        for r in self._preview_rows:
            self.preview.remove(r)
        self._preview_rows = []
        for key, value in fp.registration_fields(self.account()):
            row = Adw.ActionRow(title=_(FIELD_LABELS[key]), subtitle=value or "—", subtitle_selectable=True)
            self.preview.add(row)
            self._preview_rows.append(row)

    # ------------------------------------------------------------------ actions
    def _login(self, *_a: object) -> None:
        acc = self.account()
        problems = acc.problems()
        if problems:
            self.login_status.set_label(self._problems_text(problems))
            return
        self.login_status.set_label(_("Connecting…"))
        self._on_connect(self.server, acc, self.remember.get_active())
        self.close()

    def _register(self, *_a: object) -> None:
        acc = self.account()
        problems = acc.problems(need_password=False, new_account=True)
        if problems:
            text = self._problems_text(problems)
            if {"callsign", "name_case"} & set(problems) and acc.suggested_on():
                text += " " + _("Suggestion: “{on}”.").format(on=acc.suggested_on())
            self.reg_status.set_label(text)
            return
        self.register_btn.set_sensitive(False)
        self.reg_status.set_label(_("Sending…"))
        self.ctx.save_frn_account(fp.FrnAccount(acc.email, "", acc.callsign, acc.name, acc.country, acc.city),
                                  remember_password=False)

        def done(answer: str) -> None:
            self.register_btn.set_sensitive(True)
            if answer == "ok":
                self.reg_status.set_label(_("Registered. The FRN password is on its way to {email}. Enter it on "
                                            "the login page.").format(email=acc.email))
                self.stack.set_visible_child_name("login")
                self.login_status.set_label(_("Check your e-mail for the FRN password."))
            elif answer == "rejected":
                self.reg_status.set_label(_("The FRN system rejected the registration. It sends the reason to "
                                            "{email}; most often the operator name does not follow the rules "
                                            "(“CALLSIGN, Name”).").format(email=acc.email))
            else:
                self.reg_status.set_label(_("This name is already registered. If it is yours, use the password "
                                            "from the earlier e-mail; otherwise change the name."))

        def failed(exc: BaseException) -> None:
            self.register_btn.set_sensitive(True)
            self.reg_status.set_label(_("Registration failed: {problem}").format(
                problem=getattr(exc, "detail", "") or str(exc)))
        self.ctx.frn_register(acc, done, failed, self.sysman)
