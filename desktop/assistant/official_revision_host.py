"""Original Host transaction binding for the separate two-final candidate.

Only an explicit software fixture pairing is currently constructible. No
renderer command submits a revision, no extra Agent, Key or new workbench.
The same original Host._ask_dsh_locked, delegation and observation tables
remain authoritative. Real native consent/Unix launch remains separate.
"""
from threading import RLock
from . import delegation
from .official_voice_revision_pair import RevisionSpeechPair,RevisionSpeechReceipt,RevisionVoiceTicket
from .official_desktop_link import _ID


class OfficialRevisionDesktopLink:
    """Same paired official task transport; old revision retirement does NOT
    abort the whole batch. The transport is a separately owned fixture here,
    never a fallback from the real P7 link or a typed input route.
    """
    is_loopback_fixture=True
    is_team_fixture=False
    is_team_mode=False
    restarted=False
    def __init__(self,pair,transport,*,fixture_only):
        if (fixture_only is not True or type(pair) is not RevisionSpeechPair or not pair._approval.revision_fixture
                or not all(callable(getattr(transport,k,None)) for k in ('submit','onset','close'))):
            raise ValueError('separate owned revision pairing required')
        self.pair=pair;self._transport=transport
        self._lock=RLock();self._ticket=None;self._sent=set();self._closed=False;self._failed=False
        self.session_id=None;self.model_posts=0
    def bind(self,ticket):
        with self._lock:
            if self._closed or self._failed or type(ticket) is not RevisionVoiceTicket or ticket.pair is not self.pair:return False
            before=self._ticket
            if before is None and ticket.revision!=1 or before is not None and (before.revision!=1 or ticket.revision!=2 or not before.veto.is_set()):return False
            self._ticket=ticket;self.model_posts=0;return True
    def notify_onset(self,offer):
        try:
            with self._lock:
                if self._closed or self._failed:return False
            return self._transport.onset(offer) is True
        except Exception:return False
    def reset_task(self,task_id,revision):
        with self._lock:t=self._ticket
        if t is None or (t.pair.task_id,t.revision)!=(task_id,revision):return
        # Actual first successor onset, not generic Stop; old worker reset
        # must not destroy the same owned official session. A later exact
        # explicit Stop always separately resets the whole pairing.
        if revision==1 and self.pair.onset_current(self.pair._owner,t):return
        self.reset()
    def reset(self):
        with self._lock:
            if self._closed:return
            self._closed=True;self._ticket=None
        self.pair.reset()
        self._transport.close() # local channel only; no official-app kill
    def ask(self,owner,request_id,text,admit,*,task_id=None,revision=None,current=None,on_progress=None,**kw):
        if kw or not callable(admit) or not callable(current) or not callable(on_progress):raise ValueError('exact revision ask only')
        with self._lock:
            t=self._ticket
            if (self._closed or self._failed or t is None or t in self._sent
                    or (t.pair.task_id,t.revision,t.request_id)!=(task_id,revision,request_id) or t.receipt.text!=text):
                raise ValueError('unknown local revision')
            self._sent.add(t) # attempt cannot be refunded, even if never sent
        # Original Host actual current/once admission, not an arbitrary UI send.
        if not self.pair.task_current(t) or current() is not True or admit() is not True or current() is not True:return None
        def bind_session(sid):
            if type(sid) is not str or not _ID.fullmatch(sid) or current() is not True or not self.pair.task_current(t):return False
            with self._lock:
                if self._closed or self._ticket is not t or self.session_id is not None and self.session_id!=sid:return False
                self.session_id=sid;return True
        try:r=self._transport.submit(t,current,on_progress,bind_session)
        except Exception:
            with self._lock:
                if self._ticket is t and not t.veto.is_set():self._failed=True
            raise
        if current() is not True or not self.pair.task_current(t):return None
        if (type(r) is not dict or set(r)!={'taskId','revision','requestId','sessionId','text','actualTerminal','queueIdleKnown','modelPosts'}
                or (r['taskId'],r['revision'],r['requestId'])!=(task_id,revision,request_id)
                or type(r['sessionId']) is not str or not _ID.fullmatch(r['sessionId'])
                or r['actualTerminal'] is not True or r['queueIdleKnown'] is not True or type(r['modelPosts']) is not int or r['modelPosts']!=1
                or type(r['text']) is not str or not 0<len(r['text'].encode('utf-8'))<=16384 or not r['text'].strip()):
            with self._lock:self._failed=True
            raise RuntimeError('Unconfirmed exact official revision result')
        with self._lock:
            if self._closed or self._ticket is not t or self.session_id!=r['sessionId']:raise RuntimeError('Foreign official session')
            self.session_id=r['sessionId'];self.model_posts=1
        on_progress('text_formed')
        return r['text'] if current() is True and self.pair.task_current(t) else None


class RevisionHostBinding:
    """Trusted in-process sole original task owner for one explicit pair.

    A complete authenticated ASR receipt is necessary but not sufficient.
    Host._ask_dsh_locked must commit actual SQLite start/revise first; only
    then bind the exact request ID to the already-selected voice snapshot.
    """
    def __init__(self,host,root_reservation,link,*,fixture_only):
        from desktop.host import Host
        if (fixture_only is not True or not isinstance(host,Host) or type(link) is not OfficialRevisionDesktopLink
                or type(root_reservation) is not delegation._RevisionVoiceRoot or root_reservation.app is not host.assistant
                or root_reservation.project!=host.dsh_project or root_reservation.task_id!=link.pair.task_id
                or host.dsh is not link or host._dsh_text_only is not True or host._pet_preview._platform is not None
                or host._continuous_voice is not None or host._official_revision_voice is not None
                or host._dsh_task is not None or host._local_reply is not None or host._closing):
            raise ValueError('fresh original isolated revision Host required')
        self.host,self.root,self.link=host,root_reservation,link
        self.pair=link.pair;self.owner=self.pair._owner;self.profile=host.assistant;self.project=host.dsh_project
        self._task=self._turn=self._ticket=self._pending=self._current=self._committed_task=None
        self._onset_witness=None;self._ended=False
        with host.lock:
            if host._official_revision_voice is not None or host._dsh_task is not None or host._closing:raise ValueError('revision Host occupied')
            host._official_revision_voice=self
    def _selected(self):
        h=self.host
        return (not self._ended and not h._closing and h._official_revision_voice is self and h.assistant is self.profile
                and self.profile._profile_file_current(self.profile.path) and h.dsh_project==self.project and h.dsh is self.link)
    def _live_receipt(self,r):
        if not self._selected() or type(r) is not RevisionSpeechReceipt or r.request.pair is not self.pair:return False
        t=self._ticket
        return self.pair.task_current(t) if t is not None and t.receipt is r else self._pending is r and self.pair._source_current(r.request)
    def valid_admission(self,prompt,revise,current):
        r=self._pending;h=self.host
        return (self._selected() and type(r) is RevisionSpeechReceipt and r.text==prompt and self._current is current
                and self._live_receipt(r) and h._dsh_task is self._task and revise is self._task
                and (r.request.revision==1 and self._task is None
                     or r.request.revision==2 and self._task is not None and self._task.revision==1
                        and h._speech_current_locked(self._onset_witness) and delegation.revision_pause_confirmed(self.profile,self._task)))
    def note_local_commit(self,task,turn):
        # Called only by the original Host immediately after its actual
        # SQLite start/revise and exact local turn assignment. Capture may
        # be withdrawn even at this instant. Retain only local ownership for
        # unknown Stop; never infer an effective audio/task ticket here.
        h=self.host
        if (h._official_revision_voice is not self or h.assistant is not self.profile
                or h._dsh_task is not task or h._local_reply is not turn
                or task.task_id!=self.root.task_id or task.source!='voice'
                or task.project!=self.project or task.revision not in (1,2)):
            return False
        self._committed_task=task
        return True
    def bind_admitted(self,task,turn):
        h=self.host;r=self._pending
        if (not self._selected() or type(r) is not RevisionSpeechReceipt or task is not h._dsh_task or turn is not h._local_reply
                or self._committed_task is not task or task.task_id!=self.root.task_id or task.revision!=r.request.revision
                or task.goal!=r.text or task.source!='voice' or not delegation.current(self.profile,task)):return False
        ticket=self.pair.accept_task(self.owner,r,turn.id,lambda actual:actual is r and self._selected() and h._dsh_task is task
            and h._local_reply is turn and not turn.revoked and delegation.current(self.profile,task))
        if ticket is None or not self.link.bind(ticket):return False
        self._ticket=ticket;self._task=task;self._turn=turn;self._pending=None
        return True
    def submit(self,receipt):
        # Call only after original complete source + authenticated ASR final.
        h=self.host
        with h.lock:
            if (not self._selected() or type(receipt) is not RevisionSpeechReceipt or receipt.request.pair is not self.pair
                    or self._pending is not None or not self.pair._source_current(receipt.request) or self.pair._receipt is not receipt):return False
            self._pending=receipt;self._current=lambda:self._live_receipt(receipt)
            ok=h._ask_dsh_locked(receipt.text,revise=self._task,source='voice',fresh=True,voice_current=self._current,revision_voice=self)
            if not ok or self._pending is not None:
                self._pending=None;self.close_local();return False
            return True
    def expected_onset(self,task,turn=None):
        t=self._ticket
        return (self._selected() and self._task is task and (turn is None or self._turn is turn)
                and type(t) is RevisionVoiceTicket and t.revision==1 and self.pair.onset_current(self.owner,t))
    def onset(self):
        # Source reader already set the exact ticket Event. This worker
        # performs original SQLite pause and notifies official control after
        # releasing Host.lock; no model/transport work in reader/Host lock.
        h=self.host;t=self._ticket;offer=self.pair.take_onset(self.owner,t)
        if offer is None:return False
        with h.lock:
            witness=h._bind_dsh_onset(lambda:self.expected_onset(self._task))
            if witness is None or not delegation.revision_pause_confirmed(self.profile,self._task):
                self.close_local();return False
        if not self.link.notify_onset(offer):self.close_local();return False
        with h.lock:
            if not self._selected() or not h._speech_current_locked(witness) or not self.expected_onset(self._task):
                self.close_local();return False
            self._onset_witness=witness;return True
    def close_local(self):
        self._ended=True;self._pending=None;self.link.reset()
    def withdraw(self):
        self.close_local()
        h=self.host
        with h.lock:
            task=self._committed_task
            if h._task_matches(task) and h._dsh_unknown_stop is not task:
                h._dsh_stop_locked(task)
