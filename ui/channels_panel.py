"""Left column: channel sections (public, private, favourites) with search, and active users."""
from __future__ import annotations

from collections.abc import Callable

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk  # noqa: E402

from core.i18n import N_, _  # noqa: E402
from core.models import Channel, ChannelKind, PttLink, PttState, ServerStatus, User, UserStatus, VoiceServer  # noqa: E402

MAX_USERS = 60


ERRORS = {
    "frn_wrong_login": N_("FRN login refused: wrong e-mail or password, or no account on this server's system"),
    "frn_blocked": N_("you are blocked in this FRN net"),
    "frn_refused": N_("the FRN server refused the login"),
    "frn_unreachable": N_("FRN server not reachable"),
    "frn_timeout": N_("no answer from the FRN server"),
    "frn_protocol": N_("unexpected data from the FRN server"),
    "frn_closed": N_("the FRN server closed the connection"),
    "unreachable": N_("server not reachable"),
    "timeout": N_("no answer from the server"),
    "tls": N_("secure connection failed"),
    "cert_changed": N_("server certificate changed – refused for your safety"),
    "dropped": N_("connection lost"),
    "protocol": N_("unexpected data from the server"),
    "kicked": N_("removed from the server"),
    "reject_wrong_server_password": N_("this server needs a password"),
    "reject_wrong_user_password": N_("this name is registered – choose another"),
    "reject_username_in_use": N_("this name is already in use – choose another"),
    "reject_invalid_username": N_("the server does not accept this name"),
    "reject_server_full": N_("the server is full"),
    "reject_wrong_version": N_("the server needs a different Mumble version"),
    "reject_no_certificate": N_("the server requires a registered certificate"),
    "denied": N_("not allowed on this server"),
}


def error_text(code: str) -> str:
    if code.startswith("reject_") and code not in ERRORS:
        return _("the server refused the connection")
    return _(ERRORS[code]) if code in ERRORS else (_("connection failed") if code else "")


def flag_emoji(country: str) -> str:
    """ISO 3166 alpha-2 -> regional-indicator flag (rendered by Noto Color Emoji)."""
    cc = country.upper()
    if len(cc) != 2 or not cc.isalpha():
        return "🏳"
    return "".join(chr(0x1F1E6 + ord(c) - ord("A")) for c in cc)


class ChannelRow(Gtk.ListBoxRow):
    def __init__(self, channel: Channel, favorite: bool = False, in_favorites: bool = False,
                 on_favorite: Callable[[str], object] | None = None) -> None:
        super().__init__()
        self.channel = channel
        self.favorite = favorite
        box = Gtk.Box(spacing=10, margin_start=10, margin_end=10, margin_top=5, margin_bottom=5)
        if in_favorites:
            icon, cls = "lw-globe-symbolic", "fav"
        elif channel.kind is ChannelKind.PRIVATE:
            icon, cls = "avatar-default-symbolic", "private"
        else:
            icon, cls = "lw-globe-symbolic", "public"
        box.append(Gtk.Image(icon_name=icon, css_classes=["lw-row-icon", cls]))
        box.append(Gtk.Label(label=channel.name, xalign=0, hexpand=True, css_classes=["lw-row-name"],
                             ellipsize=3))
        box.append(Gtk.Label(label=str(channel.users), css_classes=["lw-row-count"]))
        box.append(Gtk.Image(icon_name="system-users-symbolic", css_classes=["lw-row-people"]))
        self.star = Gtk.Button(icon_name="starred-symbolic" if favorite else "non-starred-symbolic",
                               css_classes=["flat", "lw-star"] + (["on"] if favorite else []),
                               valign=Gtk.Align.CENTER,
                               tooltip_text=_("Remove from favorites") if favorite else _("Add to favorites"))
        if on_favorite is not None:
            self.star.connect("clicked", lambda _b: on_favorite(channel.id))
        box.append(self.star)
        self.set_child(box)
        self.update_property([Gtk.AccessibleProperty.LABEL],
                             [_("{name}, {n} users").format(name=channel.name, n=channel.users)])


class Section(Gtk.Box):
    """Collapsible header + list."""

    def __init__(self, title: str, icon: str, css: str, on_activate: Callable[[Channel], None]) -> None:
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        self._on_activate = on_activate
        self.header = Gtk.Button(css_classes=["lw-section", css])
        hb = Gtk.Box(spacing=8)
        hb.append(Gtk.Image(icon_name=icon, css_classes=["lw-section-icon"]))
        self.title = Gtk.Label(label=title, xalign=0, hexpand=True)
        hb.append(self.title)
        self.chevron = Gtk.Image(icon_name="pan-down-symbolic", css_classes=["lw-label-dim"])
        hb.append(self.chevron)
        self.header.set_child(hb)
        self.header.connect("clicked", self._toggle)
        self.append(self.header)
        self.revealer = Gtk.Revealer(reveal_child=True, transition_type=Gtk.RevealerTransitionType.SLIDE_DOWN)
        self.list = Gtk.ListBox(css_classes=["lw-list"], selection_mode=Gtk.SelectionMode.NONE)
        self.list.connect("row-activated", lambda _l, row: self._on_activate(row.channel))
        self.revealer.set_child(self.list)
        self.append(self.revealer)

    def _toggle(self, *_a: object) -> None:
        show = not self.revealer.get_reveal_child()
        self.revealer.set_reveal_child(show)
        self.chevron.set_from_icon_name("pan-down-symbolic" if show else "pan-end-symbolic")

    def set_channels(self, channels: list[Channel], favorites: set[str] | None = None,
                     in_favorites: bool = False, on_favorite: Callable[[str], object] | None = None) -> None:
        while (row := self.list.get_row_at_index(0)) is not None:
            self.list.remove(row)
        favs = favorites or set()
        for c in channels:
            self.list.append(ChannelRow(c, c.id in favs, in_favorites, on_favorite))
        self.set_visible(bool(channels) or in_favorites)

    def rows(self) -> list[ChannelRow]:
        out, i = [], 0
        while (row := self.list.get_row_at_index(i)) is not None:
            out.append(row)
            i += 1
        return out


class CommunitySection(Gtk.Box):
    """POLISH RADIO COMMUNITY: the Polish servers of the catalogue one click away, with people online.
    Only server-level counts (UDP ping); nobody's location is shown."""

    def __init__(self, on_server: Callable[[VoiceServer], None], on_more: Callable[[], None]) -> None:
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        self._on_server = on_server
        self.header = Gtk.Button(css_classes=["lw-section", "polish"],
                                 tooltip_text=_("Polish CB, PMR and radio servers"))
        hb = Gtk.Box(spacing=8)
        hb.append(Gtk.Label(label=flag_emoji("PL"), css_classes=["lw-flag"]))
        hb.append(Gtk.Label(label=_("POLISH RADIO COMMUNITY"), xalign=0, hexpand=True, ellipsize=3,
                            max_width_chars=18))
        self.chevron = Gtk.Image(icon_name="pan-down-symbolic", css_classes=["lw-label-dim"])
        hb.append(self.chevron)
        self.header.set_child(hb)
        self.header.connect("clicked", self._toggle)
        self.append(self.header)
        inner = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.list = Gtk.ListBox(css_classes=["lw-list"], selection_mode=Gtk.SelectionMode.NONE)
        self.list.connect("row-activated", lambda _l, row: self._on_server(row.server))
        inner.append(self.list)
        self.more = Gtk.Button(label=_("All Polish servers…"), css_classes=["flat", "lw-more"],
                               halign=Gtk.Align.START, margin_start=10)
        self.more.connect("clicked", lambda *_a: on_more())
        inner.append(self.more)
        self.revealer = Gtk.Revealer(reveal_child=True, child=inner,
                                     transition_type=Gtk.RevealerTransitionType.SLIDE_DOWN)
        self.append(self.revealer)

    def _toggle(self, *_a: object) -> None:
        show = not self.revealer.get_reveal_child()
        self.revealer.set_reveal_child(show)
        self.chevron.set_from_icon_name("pan-down-symbolic" if show else "pan-end-symbolic")

    def set_servers(self, servers: list[VoiceServer], status: dict[str, ServerStatus],
                    labels: Callable[[VoiceServer], str]) -> None:
        while (row := self.list.get_row_at_index(0)) is not None:
            self.list.remove(row)
        for srv in servers:
            row = Gtk.ListBoxRow(css_classes=["lw-community-row"], tooltip_text=srv.address)
            row.server = srv
            box = Gtk.Box(spacing=8, margin_start=14, margin_end=10, margin_top=4, margin_bottom=4)
            texts = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, hexpand=True)
            texts.append(Gtk.Label(label=srv.title, xalign=0, ellipsize=3, max_width_chars=18,
                                   css_classes=["lw-row-name"]))
            texts.append(Gtk.Label(label=labels(srv), xalign=0, ellipsize=3, max_width_chars=18,
                                   css_classes=["lw-label-faint", "lw-small"]))
            box.append(texts)
            if srv.rf_linked:
                box.append(Gtk.Image(icon_name="lw-tower-symbolic", css_classes=["lw-rf-linked"],
                                     tooltip_text=_("Relayed to real radio gateways: what you say may go on "
                                                    "air")))
            st = status.get(srv.address)
            if st is None:
                count = "?"
            elif not st.online:
                count = "–"
            elif st.version == "FRN":
                count = _("FRN")
            else:
                count = str(st.users)
            row.count = Gtk.Label(label=count, css_classes=["lw-rx-users"], valign=Gtk.Align.CENTER,
                                  tooltip_text=_("People online now"))
            box.append(row.count)
            row.set_child(box)
            self.list.append(row)
        self.set_visible(bool(servers))

    def rows(self) -> list[Gtk.ListBoxRow]:
        out, i = [], 0
        while (row := self.list.get_row_at_index(i)) is not None:
            out.append(row)
            i += 1
        return out


class ChannelsPanel(Gtk.Box):
    def __init__(self, on_select: Callable[[str], None], on_favorite: Callable[[str], object] | None = None,
                 on_find_server: Callable[[], None] | None = None,
                 on_disconnect: Callable[[], None] | None = None,
                 on_community_server: Callable[[VoiceServer], None] | None = None,
                 on_polish_servers: Callable[[], None] | None = None) -> None:
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self._on_select = on_select
        self._on_favorite = on_favorite
        self._on_find_server = on_find_server
        self._on_disconnect = on_disconnect
        self._link = PttLink.DEMO
        self._channels: list[Channel] = []
        self._favorites: list[Channel] = []
        self._current: str | None = None

        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, css_classes=["lw-panel"], vexpand=True)
        head = Gtk.Box(margin_start=14, margin_end=8, margin_top=10, margin_bottom=8)
        self.title = Gtk.Label(label=_("CHANNELS"), xalign=0, hexpand=True, css_classes=["lw-panel-title"])
        head.append(self.title)
        self.search_btn = Gtk.ToggleButton(icon_name="system-search-symbolic", css_classes=["flat"],
                                           tooltip_text=_("Search channels"))
        head.append(self.search_btn)
        card.append(head)
        # which voice server the channels belong to (demo until the user connects)
        srv = Gtk.Box(spacing=8, margin_start=12, margin_end=8, margin_bottom=8, css_classes=["lw-server-bar"])
        self.server_icon = Gtk.Image(icon_name="network-offline-symbolic", css_classes=["lw-label-dim"])
        srv.append(self.server_icon)
        texts = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, hexpand=True, valign=Gtk.Align.CENTER)
        self.server_name = Gtk.Label(label=_("Demo channels"), xalign=0, ellipsize=3, css_classes=["lw-row-name"])
        self.server_info = Gtk.Label(label=_("simulated, nothing is sent"), xalign=0, ellipsize=3,
                                     css_classes=["lw-label-faint"])
        texts.append(self.server_name)
        texts.append(self.server_info)
        srv.append(texts)
        self.server_btn = Gtk.Button(label=_("Connect"), valign=Gtk.Align.CENTER, css_classes=["lw-connect-btn"],
                                     tooltip_text=_("Choose a voice server and talk with real people"))
        self.server_btn.connect("clicked", self._server_clicked)
        self.leave_btn = Gtk.Button(label=_("Disconnect"), css_classes=["lw-stop-btn"], sensitive=False,
                                    tooltip_text=_("Leave the voice server"))
        self.leave_btn.connect("clicked", lambda _b: self._on_disconnect and self._on_disconnect())
        stack = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6, valign=Gtk.Align.CENTER)
        stack.append(self.server_btn)
        stack.append(self.leave_btn)
        self.server_buttons = stack
        srv.append(stack)
        self.server_bar = srv
        card.append(srv)
        card.append(Gtk.Separator(css_classes=["lw-sep"]))
        self.search = Gtk.SearchEntry(placeholder_text=_("Search channels"), css_classes=["lw-search"],
                                      margin_start=10, margin_end=10, margin_top=8)
        self.search_rev = Gtk.Revealer(child=self.search)
        self.search_btn.bind_property("active", self.search_rev, "reveal-child")
        self.search_btn.connect("toggled", self._search_toggled)
        self.search.connect("search-changed", lambda *_: self._refill())
        self.search.connect("stop-search", lambda *_: self.search_btn.set_active(False))
        card.append(self.search_rev)

        scroller = Gtk.ScrolledWindow(vexpand=True, hscrollbar_policy=Gtk.PolicyType.NEVER)
        lists = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2, margin_bottom=8)
        self.community = CommunitySection(on_community_server or (lambda _s: None),
                                          on_polish_servers or (lambda: None))
        self.community.set_visible(False)
        lists.append(self.community)
        self.public = Section(_("PUBLIC CHANNELS"), "lw-globe-symbolic", "public", self._activate)
        self.private = Section(_("PRIVATE CHANNELS"), "changes-prevent-symbolic", "private", self._activate)
        self.favorites = Section(_("FAVORITES"), "starred-symbolic", "fav", self._activate)
        for s in (self.public, self.private, self.favorites):
            lists.append(s)
        scroller.set_child(lists)
        card.append(scroller)
        self.append(card)

        self.users_card = users = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, css_classes=["lw-panel"])
        uh = Gtk.Button(css_classes=["lw-section"])
        ub = Gtk.Box(spacing=8, margin_top=4, margin_bottom=4)
        ub.append(Gtk.Image(icon_name="system-users-symbolic", css_classes=["lw-section-icon"]))
        ub.append(Gtk.Label(label=_("ACTIVE USERS"), xalign=0, hexpand=True, css_classes=["lw-panel-title"],
                            ellipsize=3))         # narrow windows: the column is 260 px
        self.users_chevron = Gtk.Image(icon_name="pan-up-symbolic", css_classes=["lw-label-dim"])
        ub.append(self.users_chevron)
        uh.set_child(ub)
        users.append(uh)
        users.append(Gtk.Separator(css_classes=["lw-sep"]))
        self.users_list = Gtk.ListBox(css_classes=["lw-list"], selection_mode=Gtk.SelectionMode.NONE,
                                      margin_top=4, margin_bottom=6)
        users_scroll = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, propagate_natural_height=True,
                                          max_content_height=232, min_content_height=80, child=self.users_list)
        self.users_rev = Gtk.Revealer(child=users_scroll, reveal_child=True)
        uh.connect("clicked", self._toggle_users)
        users.append(self.users_rev)
        self.append(users)

    def set_beside_servers(self) -> None:
        """Next to the Talk page, which shows the server, the people and Disconnect itself: only the rooms are left."""
        self.server_buttons.set_visible(False)
        self.server_bar.set_visible(False)
        self.users_card.set_visible(False)
        self.title.set_label(_("Rooms"))
        self.title.set_css_classes(["lw-home-sub"])
        for section, title in ((self.public, _("Open to everyone")), (self.private, _("Private")),
                               (self.favorites, _("Favourites"))):
            section.title.set_label(title)

    def _server_clicked(self, *_a: object) -> None:
        if self._on_find_server:                     # while connected: pick another server
            self._on_find_server()

    def set_server(self, state: PttState) -> None:
        self._link = state.link
        srv = state.server
        title = srv.title if srv else ""
        if state.link is PttLink.CONNECTED:
            icon, name = "network-transmit-receive-symbolic", title
            info = _("{n} online • you are {name}").format(n=state.users_online, name=state.username)
        elif state.link is PttLink.CONNECTING:
            icon, name, info = "network-wired-acquiring-symbolic", title, _("connecting…")
        elif state.link is PttLink.ERROR:
            icon, name, info = "network-error-symbolic", _("Demo channels"), error_text(state.error)
        else:
            icon, name, info = "network-offline-symbolic", _("Demo channels"), _("simulated, nothing is sent")
        self.server_icon.set_from_icon_name(icon)
        self.server_name.set_label(name)
        self.server_info.set_label(info)
        self.server_info.set_tooltip_text(info)
        connecting = state.link is PttLink.CONNECTING
        self.leave_btn.set_sensitive(connecting or state.link is PttLink.CONNECTED)
        self.leave_btn.set_label(_("Cancel") if connecting else _("Disconnect"))
        self.leave_btn.set_tooltip_text(_("Stop connecting") if connecting else _("Leave the voice server"))

    def _toggle_users(self, *_a: object) -> None:
        show = not self.users_rev.get_reveal_child()
        self.users_rev.set_reveal_child(show)
        self.users_chevron.set_from_icon_name("pan-up-symbolic" if show else "pan-down-symbolic")

    def _search_toggled(self, b: Gtk.ToggleButton) -> None:
        if b.get_active():
            self.search.grab_focus()
        else:
            self.search.set_text("")

    def _activate(self, channel: Channel) -> None:
        self._on_select(channel.id)

    def set_channels(self, channels: list[Channel], favorites: list[Channel] | None = None) -> None:
        self._channels = list(channels)
        self._favorites = list(favorites or [])
        self._refill()

    def _refill(self) -> None:
        t = self.search.get_text().strip().lower()
        match = [c for c in self._channels if not t or t in c.name.lower() or t in c.description.lower()]
        favs = {c.id for c in self._favorites}
        cb = self._on_favorite
        rest = [c for c in match if c.id not in favs]          # a starred channel moves to FAVORITES
        self.public.set_channels([c for c in rest if c.kind is ChannelKind.PUBLIC], favs, on_favorite=cb)
        self.private.set_channels([c for c in rest if c.kind is ChannelKind.PRIVATE], favs, on_favorite=cb)
        self.favorites.set_channels([c for c in self._favorites if c in match], favs, in_favorites=True,
                                    on_favorite=cb)
        self.mark_current(self._current)

    def mark_current(self, channel_id: str | None) -> None:
        self._current = channel_id
        for section in (self.public, self.private, self.favorites):
            for row in section.rows():
                if row.channel.id == channel_id:
                    row.add_css_class("lw-current")
                else:
                    row.remove_css_class("lw-current")

    def set_users(self, users: list[User]) -> None:
        while (row := self.users_list.get_row_at_index(0)) is not None:
            self.users_list.remove(row)
        for u in users[:MAX_USERS]:
            box = Gtk.Box(spacing=10, margin_start=12, margin_end=12, margin_top=5, margin_bottom=5)
            if u.country:
                box.append(Gtk.Label(label=flag_emoji(u.country), css_classes=["lw-flag"], tooltip_text=u.country))
            else:                       # Mumble does not tell where people are
                box.append(Gtk.Image(icon_name="avatar-default-symbolic", css_classes=["lw-label-dim"]))
            box.append(Gtk.Label(label=u.callsign, xalign=0, hexpand=True, css_classes=["lw-row-name"]))
            st = Gtk.Label(label=_(u.status.value), css_classes=["lw-user-status"])
            if u.status is UserStatus.RX:
                st.add_css_class("rx")
            box.append(st)
            row = Gtk.ListBoxRow(child=box, activatable=False)
            self.users_list.append(row)
