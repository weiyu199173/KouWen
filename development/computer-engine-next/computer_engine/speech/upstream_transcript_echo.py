"""Pinned Freefall 9c899c04a16f013cac4e5ec325580dcf4c4253e4, text-only echo.
Exact original text normalization and TranscriptEcho definitions; PCM-only VAD/PlaybackMatch omitted because system speech exposes no PCM reference.
50c26839ef8601adac9346ec96e94a1a562e6578abd0128a61c7df634f77973e  src/freefall/audio/utterance.py
e10c21f13be96025a520dcfbd10e3f0e294a53775141e4d83f042a5fdaeb7d8a  src/freefall/live/echo.py
"""
# MIT License
# 
# Copyright (c) 2026 Freefall contributors
# 
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
# 
# The above copyright notice and this permission notice shall be included in all
# copies or substantial portions of the Software.
# 
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
# SOFTWARE.
# 
from __future__ import annotations
import re
import unicodedata

# A recognizer writes what it did not hear as words in brackets: [BLANK_AUDIO],
# [ Silence ], (coughs), (upbeat music), *laughs*, ♪ ... ♪, and the fullwidth
# brackets Japanese and Chinese engines use.
_TAGS = re.compile(r"\[[^\]]*\]|\([^)]*\)|（[^）]*）|［[^］]*］|【[^】]*】|\*[^*]*\*|[♪♫]+")

# The words those annotations are made of. Everything else in brackets is
# something the user said: "search for (2024) revenue" and "translate (hello)"
# used to lose the bracketed part, which changes the request the planner gets.
# A group is dropped only when it names non-speech, and a group with a digit
# ("(2)", "(2024)") is kept whatever else it says. Anything this list does not
# know is kept: an annotation the planner reads is noise it can ignore, a word
# dropped here is a word the user said.
_TAG_WORDS = frozenset(
    {
        "blank",
        "audio",
        "silence",
        "silent",
        "pause",
        "noise",
        "noises",
        "music",
        "laughs",
        "laughing",
        "laughter",
        "cough",
        "coughs",
        "coughing",
        "sigh",
        "sighs",
        "sighing",
        "applause",
        "clapping",
        "claps",
        "beep",
        "beeps",
        "static",
        "gunshot",
        "gunshots",
        "rustling",
        "shuffling",
        "unintelligible",
        "inaudible",
        "indistinct",
        "mumbling",
        "humming",
        "singing",
        "breathing",
        "typing",
        "ringing",
        "barking",
        # the fullwidth forms (the same tags in Japanese and Chinese engines)
        "音楽",
        "雑音",
        "拍手",
        "無音",
        "咳",
        "笑い",
    }
)
_WORD = re.compile(r"[^\W_]+")  # a word, and BLANK_AUDIO as two


def _drop_tag(m: re.Match) -> str:
    """What a bracketed group becomes: " " when it is an annotation, else itself."""
    text = m.group(0)
    words = _WORD.findall(text)
    if not words or any(ch.isdigit() for ch in text):
        return " " if not words else text
    return " " if any(w.lower() in _TAG_WORDS for w in words) else text


def clean_transcript(text: str) -> str:
    """The spoken words only; "" when the transcript holds nothing but noise tags.

    Whether there is speech at all is decided with every bracketed group
    removed, as before: "(chuckles)", "[SOUND]" or "(2)" alone is not a
    request, whatever the group says. Only when there are spoken words outside
    the groups are the dictated groups kept beside them ("translate (hello)").
    """
    text = text or ""
    if not any(unicodedata.category(ch)[0] in "LN" for ch in _TAGS.sub(" ", text)):
        return ""
    return " ".join(_TAGS.sub(_drop_tag, text).split())


def _norm(text: str) -> str:
    """Lower case, no punctuation except ' and -, no combining marks (Arabic
    short vowels, decomposed accents), single spaces."""
    s = unicodedata.normalize("NFD", text.replace("’", "'").lower())
    s = "".join(
        " " if unicodedata.category(ch)[0] == "P" and ch not in "'-" else ch
        for ch in s
        if unicodedata.category(ch) != "Mn"
    )
    return " ".join(s.split()).strip(" '-")


_STOP_WORDS = {
    # English
    "stop",
    "stop it",
    "stop now",
    "stop that",
    "stop stop",
    "cancel",
    "cancel that",
    "cancel it",
    "abort",
    "halt",
    "never mind",
    "nevermind",
    "freeze",
    # French
    "arrête",
    "arrete",
    "arrêtez",
    "arretez",
    "arrête-toi",
    "arrête toi",
    "arrête ça",
    "stoppe",
    "annule",
    "annuler",
    # Spanish, Portuguese
    "para",
    "pare",
    "detente",
    "alto",
    "cancela",
    "basta",
    "parar",
    # German
    "stopp",
    "abbrechen",
    "aufhören",
    "hör auf",
    # Arabic (with and without the article and hamza forms)
    "توقف",
    "وقف",
    "قف",
    "أوقف",
    "اوقف",
    "كفى",
    "إلغاء",
    "الغاء",
    "ألغ",
    "الغ",
    # Hindi, Chinese, Japanese, Korean, Russian
    "रुको",
    "बंद करो",
    "रुक जाओ",
    "停",
    "停止",
    "停下",
    "别动",
    "取消",
    "止めて",
    "やめて",
    "ストップ",
    "止まれ",
    "멈춰",
    "그만",
    "정지",
    "стоп",
    "остановись",
    "хватит",
    "отмена",
}
_STOP_WORDS = {_norm(w) for w in _STOP_WORDS}
_POLITE = r"hey|ok|okay|please|freefall|s'il te plait|por favor|bitte|من فضلك"
_LEAD = re.compile(rf"^(?:(?:{_POLITE})\s+)+")
_TRAIL = re.compile(rf"(?:\s+(?:{_POLITE}))+$")

# The ASCII-only brackets the stop check removed before the fullwidth ones were
# added to _TAGS. A fullwidth group such as "（停止）" or "【停止】" is a stop under
# this clean, and a stop must never be lost by a wider tag list.
_ASCII_TAGS = re.compile(r"\[[^\]]*\]|\([^)]*\)|\*[^*]*\*|[♪♫]+")


def _ascii_clean(text: str) -> str:
    words = _ASCII_TAGS.sub(" ", text or "")
    if not any(unicodedata.category(ch)[0] in "LN" for ch in words):
        return ""
    return " ".join(words.split())


def _is_stop_words(cleaned: str) -> bool:
    s = _norm(cleaned)
    s = _TRAIL.sub("", _LEAD.sub("", s)).strip()
    if s in _STOP_WORDS:
        return True
    # "stop, stop" / "arrête arrête"
    parts = s.split()
    return len(parts) in (2, 3) and len(set(parts)) == 1 and parts[0] in _STOP_WORDS


def is_stop(text: str) -> bool:
    # Every bracketed group is removed before matching, dictated or not:
    # "(clears throat) Stop." and "stop (2)" are a stop, and a running task
    # must not go on acting after the person said it. The text is also checked
    # with only ASCII brackets removed, so a fullwidth "（停止）" still stops.
    return _is_stop_words(_TAGS.sub(" ", clean_transcript(text))) or _is_stop_words(_ascii_clean(text))

# A transcript is Freefall's own words coming back only when it is long and
# made almost entirely of something Freefall said moments ago. Short or loose
# matches stay with the user: "open the Downloads folder" after Freefall asked
# "Should I open the Downloads folder?" is a request, not an echo.
_ECHO_WINDOW_S = 10.0
_ECHO_MIN_WORDS = 6  # or the whole reply, when it is shorter (but never under 4)
_ECHO_FLOOR_WORDS = 4
_TAIL_FLOOR_WORDS = 2  # a held tail (TranscriptEcho.verdict) under the floor: all its words matched
_ECHO_COVER = 0.8
_ECHO_KEEP = 8  # replies remembered
_ECHO_MAX_WORDS = 400
# Scripts written without spaces: one token per character.
_NO_SPACE = "\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff"
_TOKENS = re.compile(f"[{_NO_SPACE}]|[^\\s{_NO_SPACE}]+")


def _words(text: str) -> list[str]:
    return _TOKENS.findall(_norm(clean_transcript(text)))[:_ECHO_MAX_WORDS]


def word_count(text: str) -> int:
    """Words in a transcript as the echo check counts them (noise tags left
    out; scripts without spaces by character)."""
    return len(_words(text))


# Speech to text hears Freefall's "I scrolled ... and clicked" as "Scroll ...
# and click": compare stems, with tense, plural and person set aside.
_PERSON = {"i": "_p", "you": "_p", "we": "_p", "me": "_p", "us": "_p", "my": "_pp", "your": "_pp", "our": "_pp"}
_DOUBLE = re.compile(r"([b-df-hj-np-tv-z])\1$")
# A user answering Freefall's offer starts with one of these; Freefall's own
# reply rarely does. "Yes, scroll to the bottom..." after "Should I scroll to
# the bottom...?" is the user.
_ANSWERS = {"yes", "yeah", "yep", "ok", "okay", "sure", "please", "no", "nope", "oui", "si", "sí", "ja", "نعم"}


def _stem(w: str) -> str:
    if w in _PERSON:
        return _PERSON[w]
    if w.endswith("'s"):
        w = w[:-2]
    if not w.isascii() or len(w) <= 3:
        return w
    for suffix, keep in (("ies", "y"), ("ied", "y"), ("ing", ""), ("ed", ""), ("s", "")):
        if w.endswith(suffix) and len(w) - len(suffix) >= 3 and not w.endswith("ss"):
            w = w[: len(w) - len(suffix)] + keep
            break
    w = _DOUBLE.sub(r"\1", w)  # stopped -> stopp -> stop
    # A final e goes on both sides: saved/save -> sav, files/file -> fil.
    return w[:-1] if len(w) > 3 and w.endswith("e") else w


def _says_stop(words: list[str]) -> bool:
    if any(w in _STOP_WORDS for w in words):
        return True
    joined = "".join(words)  # CJK stop words come in as single characters
    return any(f"{a} {b}" in _STOP_WORDS for a, b in zip(words, words[1:])) or any(
        w in joined for w in _STOP_WORDS if len(w) > 1 and re.fullmatch(f"[{_NO_SPACE}]+", w)
    )


def _common(a: list[str], b: list[str]) -> list[int]:
    """The positions in `b` of a longest common subsequence of two word lists."""
    rows = [[0] * (len(b) + 1)]
    for x in a:
        prev, cur = rows[-1], [0]
        for j, y in enumerate(b):
            cur.append(prev[j] + 1 if x == y else max(prev[j + 1], cur[j]))
        rows.append(cur)
    i, j, hits = len(a), len(b), []
    while i and j:
        if a[i - 1] == b[j - 1]:
            hits.append(j - 1)
            i, j = i - 1, j - 1
        elif rows[i - 1][j] >= rows[i][j - 1]:
            i -= 1
        else:
            j -= 1
    return hits[::-1]


# A sentence ends at . ? ! before a space or the end ("report.pdf" and "9.30"
# stay whole), or at their full-width forms; a question ends at ? or ？.
_SENTENCE = re.compile(r".+?(?:[.?!]+(?=\s|$)|[。？！]+|$)", re.S)


class _Said:
    """One remembered reply: its stems, its sentences, and which of them ask.

    `played`: its voice went to the client (speak on, audio sent), so it
    could come back through a microphone. A barge-in shows nothing: the
    speech that cut the reply is the transcript being judged, and it may
    be the reply's own echo."""

    def __init__(self, text: str, played: bool = True) -> None:
        self.played = played
        self.stems: list[str] = []
        self.sentences: list[tuple[int, int, bool]] = []  # start, end, a question
        for part in _SENTENCE.findall(text):
            stems = [_stem(w) for w in _words(part)][: _ECHO_MAX_WORDS - len(self.stems)]
            if stems:
                asks = part.rstrip().endswith(("?", "？"))
                self.sentences.append((len(self.stems), len(self.stems) + len(stems), asks))
            self.stems.extend(stems)
        # The last word of this reply heard back after its first words were:
        # the rest of it, heard next as an utterance of its own (a pause split
        # it), is still the reply.
        self.heard_to: int | None = None

    def _sentence(self, i: int) -> tuple[int, int, bool]:
        return next(s for s in self.sentences if s[0] <= i < s[1])

    def _leads(self, hits: list[int]) -> bool:
        taken = set(hits)
        return any(start in taken or start + 1 in taken for start, _, _ in {self._sentence(h) for h in hits})

    def _skips_option(self, i: int, taken: set[int]) -> bool:
        """Word `i` is an "or" left out together with at least one word next to
        it: a side of the choice dropped ("Anna or to"), not only the "or",
        which speech to text often loses from the question coming back."""
        if self.stems[i] != "or" or i in taken:
            return False
        lo = hi = i
        while lo - 1 >= 0 and lo - 1 not in taken:
            lo -= 1
        while hi + 1 < len(self.stems) and hi + 1 not in taken:
            hi += 1
        return hi > lo

    def hear(self, hits: list[int]) -> str | None:
        """`answered`, then remember how far a reply heard from its start got."""
        answer = self.answered(hits)
        if hits and self._leads(hits):
            self.heard_to = hits[-1]
        return answer

    def answered(self, hits: list[int]) -> str | None:
        """How the words heard read as the user answering this reply's question.

        A user who answers picks words out of the question: one side of an
        "or" ("reply to Ben about the meeting on Friday" after "Should I
        reply to Anna or to Ben about the meeting on Friday?"), or the
        question without its first words ("open the Downloads folder and
        sort it by date" after "Should I open the Downloads folder and sort
        it by date?"). The question coming back keeps its first words
        ("Should I", "I can") and every option. So when the reply asked
        something and the sentences the words come from lost their first two
        words, and the words do not go on from where the reply heard back
        from its start stopped:

        - "or": they skip an "or" between the words they cover (English
          only). Only the user picks a side.
        - "tail": they are all the question's own words. That is also what
          the question sounds like coming back with its first words cut, so
          it is the user only when the reply could not have come back
          (`TranscriptEcho.verdict`).

        None: the reply coming back, or no answer to a question.
        """
        if not hits or not any(asks for _, _, asks in self.sentences):
            return None
        if self._leads(hits):
            return None  # "Should I ..." heard: the reply coming back
        if self.heard_to is not None and hits[0] > self.heard_to:
            return None  # the rest of "Should I delete the old invoices" ...
        taken = set(hits)
        if any(self._skips_option(i, taken) for i in range(hits[0], hits[-1])):
            return "or"
        if all(self._sentence(h)[2] for h in hits):
            return "tail"
        return None


class TranscriptEcho:
    """Drops a user transcript that is Freefall's own recent words.

    `note` takes what Freefall said or showed (a Live reply, a say line) and
    anything else known to be playing; `verdict` answers for a final user
    transcript. An utterance with a stop word in it is never an echo, so a
    spoken "stop" always reaches the agent. Pure and clock-injected.
    """

    def __init__(self, window: float = _ECHO_WINDOW_S) -> None:
        self.window = window
        self.recent: list[tuple[float, _Said]] = []

    def clear(self) -> None:
        self.recent.clear()

    def note(self, text: str, now: float, played: bool = True) -> None:
        """Remember `text` as Freefall's own words. `played`: its voice was
        sent to the client (see `_Said`). The default assumes the worst: it
        played."""
        said = _Said(text, played=played)
        if len(said.stems) >= _ECHO_FLOOR_WORDS:
            self.recent.append((now, said))
            del self.recent[:-_ECHO_KEEP]

    def verdict(self, text: str, now: float) -> str:
        """What a final user transcript is. "echo": Freefall's own words coming back; not shown as the user,
        tool calls refused. "tail": words that are all a question Freefall
        just played, its first words lost; shown as the user, but its tool
        calls stay refused, since that is also how the question sounds coming
        back cut. Only a reply whose voice played and that the user did not
        talk over gives "tail": with speak off nothing could come back.
        "user": anything else."""
        self.recent = [(t, w) for t, w in self.recent if now - t <= self.window]
        words = _words(text)
        # The stop check reads the words as heard: "stopped" is not a stop.
        if not words or _says_stop(words):
            return "user"
        heard = [_stem(w) for w in words]
        verdict = "user"
        for _, reply in self.recent:
            said = reply.stems
            if words[0] in _ANSWERS and said[0] != _stem(words[0]):
                continue  # an answer to this reply, not the reply
            need = max(_ECHO_FLOOR_WORDS, min(_ECHO_MIN_WORDS, len(said)))
            hits = _common(heard, said)
            # Every reply hears it, also a short "Should I delete": the rest
            # of that question may come next.
            answer = reply.hear(hits)
            if len(hits) < _ECHO_COVER * len(heard):
                continue
            if answer is None and len(words) >= _ECHO_FLOOR_WORDS and len(hits) >= need:
                verdict = "echo"
            # A tail is held under the echo floor and size too, from 2 words
            # that are all the question's: "delete them" is a whole echo of
            # "Should I delete them?" cut at the front.
            elif (
                answer == "tail"
                and reply.played
                and verdict == "user"
                and (len(words) >= _ECHO_FLOOR_WORDS or _TAIL_FLOOR_WORDS <= len(words) == len(hits))
            ):
                verdict = "tail"
        return verdict

    def is_echo(self, text: str, now: float) -> bool:
        return self.verdict(text, now) == "echo"


