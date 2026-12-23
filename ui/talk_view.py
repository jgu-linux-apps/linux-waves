"""TALK, centre (v0.0.12). Without a server: three cards with people to talk to, and tiles for the rest. On a server: its
name, the room and the large TALK key; the window puts the rooms on the left, the people and the sound on the right."""
from __future__ import annotations

from collections.abc import Callable

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk  # noqa: E402

from core.i18n import N_, _, current_language  # noqa: E402
from core.models import Community, PttLink, PttState, ServerStatus, VoiceServer  # noqa: E402

from modules.world_sdr.directory import system_timezone  # noqa: E402

from .cards import BAD, GOOD, OFF, SceneCard, big_tile  # noqa: E402
from .palette import Palette  # noqa: E402

CARDS = (("talk", N_("Conversations in Polish"), N_("People with walkie-talkies and computers, all over Poland.")),
         ("cb", N_("CB radio"), N_("The internet network of Polish CB radio stations.")),
         ("world", N_("World"), N_("Servers in other countries, mostly in English.")))
# for people who do not speak Polish: the same servers, sorted another way
CARDS_ABROAD = (("world", N_("Conversations in English"), N_("Open servers: anyone may join.")),
                ("talk", N_("Radio people"), N_("Radio amateurs and walkie-talkie fans.")),
                ("cb", N_("Other languages"), N_("Polish, German and other servers.")))
LANGUAGES = {"pl": N_("in Polish"), "en": N_("in English"), "de": N_("in German"), "fr": N_("in French")}


def status_text(srv: VoiceServer, st: ServerStatus | None) -> str:
    """People online as far as it is known: FRN tells only after a login, and silence is not "0"."""
    if st is not None and not st.online:
        return _("does not answer")
    if srv.needs_account:
        return _("needs a free FRN account")
    if st is None:
        return ""
    return _("{n} online").format(n=st.users) if st.users else _("nobody there now")


def speaks_polish() -> bool:
    """By the language of the app or the clock of the computer, not by the place whose radio is listened to."""
    return current_language() == "pl" or system_timezone() == "Europe/Warsaw"


def card_of(srv: VoiceServer, polish: bool = True) -> str:
    if not polish:
        return ("cb" if srv.country == "PL" or srv.category.startswith("pl-") else
                "talk" if srv.community in (Community.HAM, Community.PMR, Community.CB) else
                "world" if srv.language in ("", "en") else "cb")
    if srv.community is Community.CB:
        return "cb"
    return "talk" if srv.country == "PL" or srv.category.startswith("pl-") else "world"


class ServerCard(SceneCard):
    def __init__(self, view: "TalkView", card_id: str, palette: Palette, title: str, about: str) -> None:
        super().__init__(card_id, palette, title, about)
        self.view = view
        self.server: VoiceServer | None = None              # the one behind the large button
        self.play_btn.connect("clicked", lambda _b: view.join(self.server) if self.server else view.on_all())
        self.list.connect("row-activated", lambda _l, row: view.join(row.server))

    def fill(self, servers: list[VoiceServer], status: dict[str, ServerStatus], has_account: bool) -> None:
        def answers(s: VoiceServer) -> bool:
            return (st := status.get(s.address)) is None or st.online

        def people(s: VoiceServer) -> bool:
            return (st := status.get(s.address)) is not None and st.online and st.users > 0 and not s.needs_account
        # somebody is there; else no account is needed; else whatever answers. The order of the list decides the rest
        ranked = sorted(servers, key=lambda s: (not people(s), not answers(s), s.needs_account))
        self.clear()
        self.server = main = ranked[0] if ranked else None
        if main is None:
            self.set_state("", "", detail=self.about)
            self.set_button(_("All servers"), quiet=True)
            return
        text = status_text(main, status.get(main.address))
        facts = [main.title]
        if main.rf_linked:
            facts.append(_("linked to real radio"))
        if main.language in LANGUAGES and (main.language != "pl" or not self.view.polish):
            facts.append(_(LANGUAGES[main.language]))
        self.set_state(GOOD if people(main) else BAD if main.needs_account and answers(main) and not has_account else OFF,
                       text, detail=" • ".join(facts))
        self.set_button(_("Create an account and join") if main.needs_account and not has_account else _("Join"))
        self.play_btn.set_tooltip_text(main.address)
        for srv in ranked[1:]:
            row = self.add_row(srv.title, status_text(srv, status.get(srv.address)), "lw-ok" if people(srv) else "",
                               tip="\n".join(x for x in (self.view.describe(srv), srv.address,
                                                         _("linked to real radio") if srv.rf_linked else "") if x))
            row.server = srv


class TalkView(Gtk.Stack):
    def __init__(self, palette: Palette, on_join: Callable[[VoiceServer], None], on_all: Callable[[], None],
                 on_address: Callable[[], None], on_sound: Callable[[], None]) -> None:
        super().__init__(transition_type=Gtk.StackTransitionType.CROSSFADE, hhomogeneous=False, vhomogeneous=False)
        self._on_join, self.on_all = on_join, on_all
        self._servers: list[VoiceServer] = []
        self._status: dict[str, ServerStatus] = {}
        self.describe: Callable[[VoiceServer], str] = lambda _s: ""
        self._has_account = False
        self._state = PttState()
        self._key: tuple | None = None

        self.polish = speaks_polish()
        page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        top = Gtk.Box(spacing=12, margin_start=4)
        self.title = Gtk.Label(xalign=0, css_classes=["lw-home-q"], ellipsize=3, label=_("Who do you want to talk to?"))
        top.append(self.title)
        self.about = Gtk.Label(xalign=0, hexpand=True, ellipsize=3, css_classes=["lw-label-dim"], margin_top=6)
        top.append(self.about)
        page.append(top)
        cards = Gtk.Box(spacing=12, homogeneous=True, vexpand=True)
        self.cards = {cid: ServerCard(self, cid, palette, _(title), _(about))
                      for cid, title, about in (CARDS if self.polish else CARDS_ABROAD)}
        for card in self.cards.values():
            cards.append(card)
        page.append(cards)
        page.append(Gtk.Label(label=_("More"), xalign=0, margin_start=4, css_classes=["lw-home-sub"]))
        tiles = Gtk.Box(spacing=12, homogeneous=True)
        self.all_btn = big_tile("lw-server-symbolic", _("All servers"), _("The whole list, with filters"), on_all,
                                _("The whole list, with filters"))
        self.address_btn = big_tile("system-search-symbolic", _("I have a server address"), _("Type the address from your friends"),
                                    on_address)
        self.sound_btn = big_tile("lw-sliders-symbolic", _("Microphone and sound"), _("Volume, noise, echo"), on_sound)
        for tile in (self.all_btn, self.address_btn, self.sound_btn):
            tiles.append(tile)
        page.append(tiles)
        self.add_named(page, "cards")

        room = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4, css_classes=["lw-panel", "lw-home-card"])
        self.server_name = Gtk.Label(css_classes=["lw-home-q"], ellipsize=3)
        room.append(self.server_name)
        self.room_name = Gtk.Label(css_classes=["lw-label-dim"], ellipsize=3)
        room.append(self.room_name)
        self.key_slot = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, valign=Gtk.Align.CENTER, vexpand=True)
        room.append(self.key_slot)
        self.add_named(room, "room")
        self._refresh()

    def set_palette(self, palette: Palette) -> None:
        for card in self.cards.values():
            card.scene.set_palette(palette)

    def join(self, srv: VoiceServer) -> None:
        self._on_join(srv)

    def set_servers(self, servers: list[VoiceServer], status: dict[str, ServerStatus],
                    describe: Callable[[VoiceServer], str], has_account: bool = False) -> None:
        self._servers, self._status, self.describe, self._has_account = list(servers), dict(status), describe, has_account
        for cid, card in self.cards.items():
            card.fill([s for s in self._servers if card_of(s, self.polish) == cid], self._status, has_account)

    def set_state(self, state: PttState) -> None:
        self._state = state
        key = (state.link, state.error, state.server.address if state.server else "", state.channel, state.users_online)
        if key != self._key:                      # who talks changes often, nothing here depends on it
            self._key = key
            self._refresh()

    def _refresh(self) -> None:
        from .channels_panel import error_text
        st = self._state
        self.about.remove_css_class("lw-warn")
        if st.link is PttLink.CONNECTED and st.server is not None:
            self.server_name.set_label(st.server.title)
            people = _("{n} online").format(n=st.users_online)
            self.room_name.set_label(_("Room: {room}").format(room=st.channel) + f" • {people}" if st.channel else people)
            self.set_visible_child_name("room")
            return
        self.set_visible_child_name("cards")
        if st.link is PttLink.CONNECTING and st.server is not None:
            text = _("Connecting to {server}…").format(server=st.server.title)
        elif st.link is PttLink.ERROR and st.error:
            text = _("Voice server {name}: {problem}").format(name=st.server.title if st.server else "",
                                                              problem=error_text(st.error))
            self.about.add_css_class("lw-warn")
        else:
            text = _("Like a walkie-talkie, only over the internet: one person talks, the others listen.")
        self.about.set_label(text)
        self.about.set_tooltip_text(text)
