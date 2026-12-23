"""Choose a voice server: the catalogue grouped by region and category (POLAND first), filters, favourites
and recently used servers, live user counts from the Mumble UDP ping, a field for any other address and the
name others will see. Connecting directly to any server stays possible: the catalogue only helps to find one."""
from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, GLib, Gtk  # noqa: E402

from core.i18n import N_, _  # noqa: E402
from core.models import (SERVER_CATEGORIES, Community, Protocol, Region, ServerCategory,  # noqa: E402
                         ServerStatus, VoiceServer)
from modules.world_ptt import catalog  # noqa: E402
from modules.world_ptt.servers import parse_address  # noqa: E402

from .channels_panel import flag_emoji  # noqa: E402
from .talk_view import speaks_polish  # noqa: E402

if TYPE_CHECKING:
    from app.context import AppContext

COMMUNITY_LABELS = {Community.CB: N_("CB radio"), Community.PMR: N_("PMR446 walkie-talkies"),
                    Community.HAM: N_("radio amateurs"), Community.GENERAL: N_("open to everyone")}
COMMUNITY_SHORT = {Community.CB: N_("CB"), Community.PMR: N_("PMR"), Community.HAM: N_("HAM"),
                   Community.GENERAL: N_("General")}
LANGUAGE_LABELS = {"pl": N_("Polish"), "en": N_("English"), "de": N_("German"), "fr": N_("French")}
REGION_LABELS = {Region.POLAND: N_("POLAND"), Region.EUROPE: N_("EUROPE"), Region.WORLD: N_("WORLD"),
                 Region.PRIVATE: N_("PRIVATE")}
CATEGORY_LABELS = {   # titles of core.models.SERVER_CATEGORIES, for the translation catalogue
    "pl-cb": N_("POLISH CB RADIO"), "pl-chat": N_("POLISH RADIO CHAT"), "pl-ham": N_("POLISH HAM RADIO"),
    "pl-dx": N_("POLISH DX"), "pl-general": N_("POLISH GENERAL"), "eu-cb": N_("EUROPE CB"),
    "eu-dx": N_("EUROPE DX"), "eu-chat": N_("EUROPE RADIO CHAT"), "world-01": N_("WORLD 01"),
    "world-dx": N_("WORLD DX"), "world-chat": N_("INTERNATIONAL RADIO CHAT"), "my-group": N_("MY GROUP"),
    "family": N_("FAMILY RADIO"), "private": N_("PRIVATE STATIONS")}
DESCRIPTIONS = {   # built-in descriptions are English in code; translated through the catalogue
    "gridofshadows.pl": N_("Polish Free Radio Network 'Siatka Cieni': PMR446 radio gateways across Poland. The "
                           "Siatka_cieni room carries the network live; what you say there may be sent on air "
                           "by the gateways. Rules: gridofshadows.pl/regulamin.htm."),
    "polska.frn-polska.com.pl:10024": N_("The largest Polish internet CB network: dozens of CB and PMR radio "
                                         "gateways (net 'C B'). FRN protocol: needs a free FRN account "
                                         "(registration by e-mail); what you say goes on air through the "
                                         "gateways."),
    "gridofshadows.pl:10024": N_("The FRN side of 'Siatka Cieni' (net 'Siatka cieni', about 30 PMR446 gateways). "
                                 "Needs a free FRN account; what you say goes on air. Rules: "
                                 "gridofshadows.pl/regulamin.htm."),
    "mumble.disroot.org": N_("Open community server of the Disroot collective; many small rooms, anyone may "
                             "join."),
    "waw.zlomformatyk.pl": N_("Polish community server (gamers); usually quiet."),
    "mumble.fsf.org": N_("FSF's server; the 'Free Space' room is open for everyone."),
    "mumble.f4iaa.fr": N_("French radio amateurs. Use your callsign as the name; some rooms are linked to real "
                          "transmitters."),
    "mumble.talkkonnect.com": N_("International walkie-talkie and radio gateway community; HAM-CB room."),
    "mumble.freifunk.net": N_("German community network Freifunk; regional rooms, mostly German."),
    "mumble.debian.net": N_("Debian project's server; often empty."),
    "mumble.emacsconf.org": N_("Server of the EmacsConf conference; the Lobby room is for general chat."),
}
ACCESS = (("", N_("Public and mine")), ("public", N_("Public")), ("private", N_("Added by me")))


def category_title(cat: ServerCategory) -> str:
    return _(CATEGORY_LABELS.get(cat.id, cat.title))


def describe(srv: VoiceServer) -> str:
    """Translated description: by address first (one host can serve Mumble and FRN), then by host."""
    for key in (srv.address, srv.host):
        if key in DESCRIPTIONS:
            return _(DESCRIPTIONS[key])
    return srv.description or _("added by you")


def status_text(st: ServerStatus | None, pinging: bool) -> tuple[str, str, list[str]]:
    """(label, tooltip, css) for the users column."""
    if st is None:
        return ("…" if pinging else "?"), _("Checking…"), []
    if not st.online:
        return _("no answer"), _("The server did not answer (it may still accept connections)."), ["full"]
    if st.version == "FRN":
        return _("online"), _("The FRN port answers • {ms} ms").format(ms=st.ping_ms), []
    text = f"{st.users}/{st.max_users}" if st.max_users else str(st.users)
    tip = _("People online now / places • {ms} ms • Mumble {ver}").format(ms=st.ping_ms, ver=st.version)
    return text, tip, ([] if st.users else ["full"])


class ServerFinder(Adw.Dialog):
    def __init__(self, ctx: "AppContext", on_connect: Callable[[VoiceServer, str, str, bool], None],
                 country: str = "", own_address: bool = False) -> None:
        super().__init__(title=_("Find a voice server"), content_width=820, content_height=720)
        self.ctx = ctx
        self._on_connect = on_connect
        self._status: dict[str, ServerStatus] = dict(getattr(ctx, "server_status", {}) or {})
        self._pinging = False
        self._filling = False

        view = Adw.ToolbarView()
        header = Adw.HeaderBar()
        self.refresh = Gtk.Button(icon_name="view-refresh-symbolic", tooltip_text=_("Check the servers again"))
        self.refresh.connect("clicked", lambda *_a: self.ping())
        header.pack_start(self.refresh)
        view.add_top_bar(header)

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10, margin_start=16, margin_end=16,
                      margin_top=8, margin_bottom=12)
        who = Gtk.Box(spacing=8)
        who.append(Gtk.Label(label=_("Your name on the server"), css_classes=["lw-label-dim"]))
        self.username = Gtk.Entry(text=ctx.ensure_username(), hexpand=True, max_length=64,
                                  placeholder_text=_("callsign or nickname"),
                                  tooltip_text=_("Others see this name. Radio amateurs use their callsign."))
        who.append(self.username)
        box.append(who)
        box.append(self._filters(country))

        self.list = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE, css_classes=["boxed-list"])
        scroller = Gtk.ScrolledWindow(child=self.list, vexpand=True, hscrollbar_policy=Gtk.PolicyType.NEVER,
                                      min_content_height=300)
        box.append(scroller)

        add = Adw.PreferencesGroup(description=_("Any Mumble server works, also without the catalogue."))
        self.address = Adw.EntryRow(title=_("Address (host or host:port)"))
        self.address.connect("entry-activated", lambda *_a: self._connect_address())
        add.add(self.address)
        self.password = Adw.PasswordEntryRow(title=_("Server password (if it has one; not saved)"))
        add.add(self.password)
        self._user_cats = list(SERVER_CATEGORIES)
        self.category = Adw.ComboRow(title=_("Category in my list"),
                                     model=Gtk.StringList.new([category_title(c) for c in self._user_cats]))
        self.category.set_selected(next(i for i, c in enumerate(self._user_cats) if c.id == "private"))
        add.add(self.category)
        actions = Gtk.Box(spacing=8, margin_top=6, halign=Gtk.Align.END)
        self.remember = Gtk.CheckButton(label=_("Add to my list"), active=True)
        actions.append(self.remember)
        go = Gtk.Button(label=_("Connect"), css_classes=["lw-connect-btn"])
        go.connect("clicked", lambda *_a: self._connect_address())
        actions.append(go)
        other = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6, margin_top=6)
        other.append(add)
        other.append(actions)
        self.error = Gtk.Label(xalign=0, wrap=True, css_classes=["error"], visible=False)
        other.append(self.error)
        self.other = Gtk.Expander(label=_("Other server…"), child=other, expanded=own_address)
        box.append(self.other)
        if own_address:
            self.set_focus(self.address)

        box.append(Gtk.Label(xalign=0, wrap=True, css_classes=["lw-note"], label=_(
            "Talking goes over the internet to the chosen server; Linux Waves never transmits on radio itself. "
            "Rooms marked with the antenna are relayed by their operators to real radio gateways: what you say "
            "there may go on air, so follow the rules of that service (CB and PMR446 are licence-free; amateur "
            "bands need a licence). The microphone is open only while you hold TALK.")))
        view.set_content(box)
        self.set_child(view)
        self._refill()
        self.ping()

    # ---------------------------------------------------------------- filters
    def _filters(self, country: str) -> Gtk.Widget:
        servers = self.ctx.voice_servers()
        bar = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, column_spacing=6, row_spacing=6,
                          max_children_per_line=8, homogeneous=False)
        self.poland = Gtk.ToggleButton(label=f"{flag_emoji('PL')}  {_('Poland')}", css_classes=["lw-pl-quick"],
                                       tooltip_text=_("Show only Polish servers"))
        self.poland.connect("toggled", self._poland_toggled)
        self.poland.set_visible(speaks_polish())
        bar.append(self.poland)
        self._countries = [""] + catalog.countries(servers)
        self.country = Gtk.DropDown.new_from_strings(
            [_("All countries")] + [f"{flag_emoji(c)} {c}" for c in self._countries[1:]])
        self.country.set_tooltip_text(_("Country"))
        self._langs = [""] + catalog.languages(servers)
        self.language = Gtk.DropDown.new_from_strings(
            [_("All languages")] + [_(LANGUAGE_LABELS.get(lng, lng)) for lng in self._langs[1:]])
        self.language.set_tooltip_text(_("Language spoken there"))
        self._comms = [""] + [c.value for c in catalog.communities()]
        self.community = Gtk.DropDown.new_from_strings(
            [_("CB / PMR / HAM / General")] + [_(COMMUNITY_SHORT[c]) for c in catalog.communities()])
        self.community.set_tooltip_text(_("Kind of community: CB and PMR446 are licence-free, amateur radio "
                                          "(HAM) needs a licence to transmit"))
        self.access = Gtk.DropDown.new_from_strings([_(label) for _v, label in ACCESS])
        self.access.set_tooltip_text(_("Public catalogue or servers you added"))
        if country and country in self._countries:
            self.country.set_selected(self._countries.index(country))
        for dd in (self.country, self.language, self.community, self.access):
            dd.connect("notify::selected", lambda *_a: self._refill())
            bar.append(dd)
        self.reachable = Gtk.CheckButton(label=_("Answering"), tooltip_text=_("Only servers that answered"))
        self.people = Gtk.CheckButton(label=_("With people"), tooltip_text=_("Only servers with someone online"))
        for cb in (self.reachable, self.people):
            cb.connect("toggled", lambda *_a: self._refill())
            bar.append(cb)
        return bar

    def _poland_toggled(self, b: Gtk.ToggleButton) -> None:
        if self._filling:
            return
        idx = self._countries.index("PL") if b.get_active() and "PL" in self._countries else 0
        self.country.set_selected(idx)

    def current_filter(self) -> catalog.CatalogFilter:
        def val(dd: Gtk.DropDown, values: list[str]) -> str:
            i = dd.get_selected()
            return values[i] if 0 <= i < len(values) else ""
        return catalog.CatalogFilter(
            country=val(self.country, self._countries), language=val(self.language, self._langs),
            community=val(self.community, self._comms), access=val(self.access, [v for v, _l in ACCESS]),
            reachable_only=self.reachable.get_active(), with_people=self.people.get_active())

    # ---------------------------------------------------------------- data
    def servers(self) -> list[VoiceServer]:
        return self.ctx.voice_servers()

    def ping(self) -> None:
        if self._pinging:
            return
        self._pinging = True
        self.refresh.set_sensitive(False)
        if not self.ctx.ptt_ping(self.servers(), self._pinged):
            self._pinging = False
            self.refresh.set_sensitive(True)

    def _pinged(self, status: dict[str, ServerStatus]) -> None:
        self._pinging = False
        self.refresh.set_sensitive(True)
        self._status.update(status)
        self._refill()

    def _refill(self) -> None:
        f = self.current_filter()
        self._filling = True
        self.poland.set_active(f.country == "PL")
        self._filling = False
        while (row := self.list.get_row_at_index(0)) is not None:
            self.list.remove(row)
        shown = catalog.sort_servers(catalog.filter_servers(self.servers(), f, self._status), self._status)
        ud = self.ctx.userdata
        for title, picked in ((_("★ FAVOURITES"), catalog.pick(shown, ud.favorite_servers)),
                              (_("RECENTLY USED"), catalog.pick(shown, ud.recent_servers))):
            if picked:
                self.list.append(self._header(title, "lw-cat-special"))
                for srv in picked:
                    self.list.append(self._row(srv))
        groups = catalog.group(shown)
        for region in catalog.regions():
            cats = [(c, srvs) for c, srvs in groups if c.region is region]
            if f.active and not any(srvs for _c, srvs in cats):
                continue
            self.list.append(self._header(_(REGION_LABELS[region]), "lw-cat-region"))
            for cat, srvs in cats:
                if f.active and not srvs:
                    continue
                self.list.append(self._header(category_title(cat), "lw-cat"))
                if not srvs:
                    self.list.append(self._empty(cat))
                for srv in srvs:
                    self.list.append(self._row(srv))
        if not shown:
            self.list.append(self._header(_("No server matches the filters."), "lw-cat"))

    def rows_for(self, address: str) -> list[Adw.ActionRow]:
        """Rows that show the server (it may appear in favourites/recent and in its category)."""
        out, i = [], 0
        while (row := self.list.get_row_at_index(i)) is not None:
            if isinstance(row, Adw.ActionRow) and getattr(row, "server_address", "") == address:
                out.append(row)
            i += 1
        return out

    def _header(self, text: str, css: str) -> Gtk.ListBoxRow:
        row = Gtk.ListBoxRow(activatable=False, selectable=False, css_classes=[css])
        row.set_child(Gtk.Label(label=text, xalign=0, css_classes=["lw-caps"], margin_start=12, margin_top=6,
                                margin_bottom=4))
        return row

    def _empty(self, cat: ServerCategory) -> Gtk.ListBoxRow:
        text = (_("Your own servers: add one below and choose this category.") if cat.region is Region.PRIVATE
                else _("No verified public server yet."))
        row = Gtk.ListBoxRow(activatable=False, selectable=False)
        row.set_child(Gtk.Label(label=text, xalign=0, css_classes=["lw-label-faint"], margin_start=24,
                                margin_top=4, margin_bottom=6))
        return row

    def _row(self, srv: VoiceServer) -> Gtk.Widget:
        bits = ["FRN" if srv.protocol is Protocol.FRN else "MUMBLE",     # i18n: ignore
                _(COMMUNITY_LABELS[srv.community])]
        if srv.language:
            bits.append(_(LANGUAGE_LABELS.get(srv.language, srv.language)))
        if srv.protocol is Protocol.FRN and srv.net:
            bits.append(_("net “{net}”").format(net=srv.net))
        bits += [srv.address, describe(srv)]
        title = f"{flag_emoji(srv.country)}  {srv.title}" if srv.country else srv.title
        row = Adw.ActionRow(title=GLib.markup_escape_text(title),
                            subtitle=GLib.markup_escape_text(" • ".join(b for b in bits if b)),
                            subtitle_lines=4, title_lines=1)
        row.server_address = srv.address
        star_on = self.ctx.userdata.is_favorite_server(srv.address)
        row.star = Gtk.ToggleButton(icon_name="starred-symbolic" if star_on else "non-starred-symbolic",
                                    active=star_on, css_classes=["flat", "lw-star"], valign=Gtk.Align.CENTER,
                                    tooltip_text=_("Favourite server"))
        row.star.connect("toggled", lambda b, s=srv: self._star(b, s))
        row.add_prefix(row.star)
        if srv.rf_linked:
            row.add_suffix(Gtk.Image(icon_name="lw-tower-symbolic", css_classes=["lw-rf-linked"],
                                     tooltip_text=_("Relayed to real radio gateways: what you say may go on "
                                                    "air")))
        text, tip, cls = status_text(self._status.get(srv.address), self._pinging)
        row.users = Gtk.Label(label=text, css_classes=["lw-rx-users"] + cls, valign=Gtk.Align.CENTER,
                              tooltip_text=tip)
        row.add_suffix(row.users)
        if srv.source:
            src = Gtk.Button(icon_name="web-browser-symbolic", css_classes=["flat"], valign=Gtk.Align.CENTER,
                             tooltip_text=_("Source: {url}").format(url=srv.source))
            src.connect("clicked", lambda _b, u=srv.source: self._open(u))
            row.add_suffix(src)
        if not srv.builtin:
            rm = Gtk.Button(icon_name="user-trash-symbolic", css_classes=["flat"], valign=Gtk.Align.CENTER,
                            tooltip_text=_("Remove from my list"))
            rm.connect("clicked", lambda _b, s=srv: self._forget(s))
            row.add_suffix(rm)
        if srv.connectable:
            label = _("FRN login…") if srv.needs_account else _("Connect")
            tip = (_("Log in with your FRN account (or register one)") if srv.needs_account else srv.address)
            row.connect_btn = Gtk.Button(label=label, valign=Gtk.Align.CENTER, css_classes=["lw-connect-btn"],
                                         tooltip_text=tip)
            row.connect_btn.connect("clicked", lambda _b, s=srv: self._connect(s, "", False))
        else:
            row.connect_btn = Gtk.Button(label=_("Not supported yet"), valign=Gtk.Align.CENTER, sensitive=False,
                                         tooltip_text=_("The FRN net of this server is not known."))
        row.add_suffix(row.connect_btn)
        return row

    def _star(self, b: Gtk.ToggleButton, srv: VoiceServer) -> None:
        on = self.ctx.toggle_favorite_server(srv)
        b.set_icon_name("starred-symbolic" if on else "non-starred-symbolic")
        GLib.idle_add(lambda: self._refill() and False)

    def _open(self, url: str) -> None:
        root = self.get_root()
        Gtk.UriLauncher.new(url).launch(root if isinstance(root, Gtk.Window) else None, None, None)

    def _forget(self, srv: VoiceServer) -> None:
        self.ctx.forget_server(srv)
        self._refill()

    def _connect_address(self) -> None:
        try:
            host, port = parse_address(self.address.get_text())
        except ValueError:
            self.error.set_label(_("Enter a server address, for example mumble.example.org or "
                                   "mumble.example.org:64738."))
            self.error.set_visible(True)
            self.other.set_expanded(True)
            return
        cat = self._user_cats[self.category.get_selected()].id
        self._connect(VoiceServer(host, port, category=cat, public=False), self.password.get_text(),
                      self.remember.get_active())

    def _connect(self, srv: VoiceServer, password: str, remember: bool) -> None:
        self.close()
        self._on_connect(srv, self.username.get_text().strip(), password, remember)
