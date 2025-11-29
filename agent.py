import re
import pandas as pd
from datetime import timedelta
import dateparser
from typing import Optional

try:
    import spacy
    _SPACY_AVAILABLE = True
    _SPACY_NLP = None
except Exception:
    _SPACY_AVAILABLE = False
    _SPACY_NLP = None


def parse_date_from_phrase(phrase: str) -> Optional[tuple]:
    if not phrase or not str(phrase).strip():
        return None

    text = str(phrase).strip().lower()
    try:
        m = re.search(r"end of (this|next)?\s*(week|month)", text)
        if m:
            which = m.group(1) or "this"
            unit = m.group(2)
            ref = pd.Timestamp.now().date()
            if which == "next":
                if unit == "week":
                    ref = ref + timedelta(days=7)
                else:
                    ref = ref + timedelta(days=31)

            if unit == "week":
                weekday = ref.weekday()
                days_to_sunday = 6 - weekday
                target = ref + timedelta(days=days_to_sunday)
            else:
                first_next = (pd.Timestamp(ref).replace(day=1) + pd.offsets.MonthBegin(1)).date()
                target = first_next - timedelta(days=1)

            raw = pd.Timestamp(target).isoformat()
            return (pd.Timestamp(target).date().isoformat(), "special", raw)

        if "eod" in text or "end of day" in text:
            m2 = re.search(r"(?:eod|end of day)\s*(?:on\s*)?(?P<dow>mon|tue|wed|thu|fri|sat|sun)\w*", text)
            if m2:
                dow = m2.group("dow")
                dt = dateparser.parse(dow, settings={"PREFER_DATES_FROM": "future"})
                if dt:
                    return (dt.date().isoformat(), "special", dt.isoformat())
            now_raw = pd.Timestamp.now().isoformat()
            return (pd.Timestamp.now().date().isoformat(), "special", now_raw)

        # explicit 'end of month' or 'eom' handling
        m_eom = re.search(r"end of (this|next)?\s*month|eom|end of month", text)
        if m_eom:
            which = m_eom.group(1) or "this"
            ref = pd.Timestamp.now().date()
            if which == "next":
                # move to next month
                ref = (pd.Timestamp(ref).replace(day=1) + pd.offsets.MonthBegin(1)).date()
            first_next = (pd.Timestamp(ref).replace(day=1) + pd.offsets.MonthBegin(1)).date()
            target = first_next - timedelta(days=1)
            raw = pd.Timestamp(target).isoformat()
            return (pd.Timestamp(target).date().isoformat(), "special", raw)

        # patterns like '4 days left', '5 days remaining' -> compute
        m_left = re.search(r"(\d+)\s+(days?|weeks?|months?|years?)\s+(left|remaining|to go)", text)
        if m_left:
            num = int(m_left.group(1))
            unit = m_left.group(2)
            if unit.startswith("day"):
                target = pd.Timestamp.now().date() + timedelta(days=num)
            elif unit.startswith("week"):
                target = pd.Timestamp.now().date() + timedelta(weeks=num)
            elif unit.startswith("month"):
                target = (pd.Timestamp.now() + pd.offsets.MonthBegin(num)).date()
            else:
                target = pd.Timestamp.now().date() + timedelta(days=(num * 365))
            return (pd.Timestamp(target).date().isoformat(), "special", pd.Timestamp(target).isoformat())

        # generic parse fallback
        dt = dateparser.parse(phrase, settings={"PREFER_DATES_FROM": "future"})
        if dt:
            raw = dt.isoformat()
            return (dt.date().isoformat(), "dateparser", raw)

    except Exception:
        return None

    return None


def normalize_task_text(sentence: str, date_phrase: str) -> str:
    s = sentence
    if date_phrase:
        s = re.sub(re.escape(date_phrase), "", s, flags=re.IGNORECASE)

    s = re.sub(r"\b(due|by|on|before|in|next|tomorrow|today|eod|eom|end of|end)\b", "", s, flags=re.IGNORECASE)
    s = re.sub(r"[;:,]+", "", s)
    s = s.strip()
    return s if s else sentence.strip()


def extract_task_with_spacy(sentence: str) -> str:
    global _SPACY_NLP
    if not _SPACY_AVAILABLE:
        return sentence.strip()

    if _SPACY_NLP is None:
        try:
            try:
                _SPACY_NLP = spacy.load("en_core_web_sm")
            except Exception:
                _SPACY_NLP = spacy.load("en")
        except Exception:
            return sentence.strip()

    doc = _SPACY_NLP(sentence)

    for token in doc:
        if token.pos_ in ("VERB", "AUX"):
            xcomp = [c for c in token.children if c.dep_ == "xcomp" and c.pos_ == "VERB"]
            if xcomp:
                v = xcomp[0]
                dobj = [c for c in v.children if c.dep_ in ("dobj", "obj", "pobj")]
                if dobj:
                    dobj_text = " ".join([t.text for t in dobj[0].subtree])
                    return f"{v.lemma_} {dobj_text}".strip()

            for child in token.children:
                if child.dep_ in ("dobj", "obj", "pobj"):
                    obj_text = " ".join([t.text for t in child.subtree])
                    return f"{token.lemma_} {obj_text}".strip()

    root = [t for t in doc if t.head == t][0] if any(t.head == t for t in doc) else None
    if root:
        subtree = " ".join([t.text for t in root.subtree])
        if len(subtree.split()) <= 10:
            return subtree.strip()

    chunks = list(doc.noun_chunks)
    if chunks:
        largest = max(chunks, key=lambda c: len(c.text))
        return largest.text.strip()

    return normalize_task_text(sentence, "")


def make_task_brief(text: str, max_words: int = 7) -> str:
    if not text:
        return ""

    s = text.strip()
    s = re.sub(r"\b(we need to|we have to|we should|please|you should|let's|lets|i will|i'll|i need to|please|can you|could you)\b", "", s, flags=re.IGNORECASE)
    s = re.sub(r"^(to\s+)", "", s, flags=re.IGNORECASE)
    s = s.strip()
    parts = s.split()
    stops = {"the","a","an","to","for","our","your","my","this","that","please","kindly"}
    while parts and parts[0].lower() in stops:
        parts.pop(0)
    while parts and parts[-1].lower() in stops:
        parts.pop()

    if len(parts) <= max_words:
        return s
    return " ".join(parts[:max_words]) + "..."


def human_deadline_display(parsed_iso: str, detected_phrase: str) -> str:
    if parsed_iso and parsed_iso.strip():
        try:
            d = pd.to_datetime(parsed_iso).date()
            days = (d - pd.Timestamp.now().date()).days
            if days < 0:
                return f"OVERDUE ({abs(days)} days ago)"
            if days == 0:
                return "today"
            if days == 1:
                return "in 1 day"
            return f"in {days} days"
        except Exception:
            pass

    if detected_phrase:
        s = detected_phrase.strip()
        if len(s) > 40:
            return s[:37] + "..."
        return s

    return "(unknown)"


def extract_name_with_spacy(sentence: str) -> str:
    global _SPACY_NLP
    if not _SPACY_AVAILABLE:
        return ""

    if _SPACY_NLP is None:
        try:
            try:
                _SPACY_NLP = spacy.load("en_core_web_sm")
            except Exception:
                _SPACY_NLP = spacy.load("en")
        except Exception:
            return ""

    doc = _SPACY_NLP(sentence)
    for ent in doc.ents:
        if ent.label_ == "PERSON":
            return ent.text
    return ""


def extract_name_with_regex(sentence: str) -> str:
    m = re.search(r"\b(call|email|text|message)\s+([A-Z][a-zA-Z\-']+)\b", sentence)
    if m:
        return m.group(2)
    # fallback: common two-word names
    m2 = re.search(r"\b([A-Z][a-z]+)\b", sentence)
    if m2:
        return m2.group(1)
    return ""


def extract_deadlines(text: str) -> pd.DataFrame:
    if not text or not text.strip():
        return pd.DataFrame(columns=["Task", "Detected Deadline", "Parsed Deadline", "Sentence"])

    sentences = re.split(r"(?<=[.!?\n])\s+", text.strip())

    patterns = [
        r"\b\d{1,2}\s+(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\b",
        r"\b\d{1,2}/\d{1,2}/\d{2,4}\b",
        r"\b(in\s+\d+\s+(?:days?|weeks?|months?|years?))\b",
        r"\b\d+\s+(?:days?|weeks?|months?|years?)\b",
        r"\b(one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|twenty)\s+(?:days?|weeks?|months?|years?)\b",
        r"\b(\d+\s+(?:days?|weeks?|months?|years?)\s+from\s+now)\b",
        r"\b(next\s+\w+)\b",
        r"\b(tomorrow|today|yesterday)\b",
        r"\b(by\s+[^\.\,;]+)"
    ]

    extra_patterns = [
        r"\b\d+\s+(?:days?|weeks?|months?|years?)\s+(?:left|remaining|to go)\b",
        r"\bdeadline\s+(?:in\s+)?\d+\s+(?:days?|weeks?)\b",
        r"\bdeadline\s+by\s+[^\.\,;]+",
    ]

    extracted = []

    for sentence in sentences:
        sentence = sentence.strip()
        if not sentence:
            continue

        matches = []
        for p in patterns:
            for m in re.finditer(p, sentence, flags=re.IGNORECASE):
                matches.append(m.group(0))

        for p in extra_patterns:
            for m in re.finditer(p, sentence, flags=re.IGNORECASE):
                matches.append(m.group(0))

        found_candidates = []
        seen = set()
        for mstr in matches:
            key = mstr.lower().strip()
            if key not in seen:
                seen.add(key)
                found_candidates.append(mstr)

        if not found_candidates:
            try_iso = parse_date_from_phrase(sentence)
            if try_iso:
                found_candidates.append(sentence)

        if not found_candidates:
            continue

        for found in found_candidates:
            res = parse_date_from_phrase(found)
            if res:
                if len(res) == 3:
                    iso, parsed_by, parsed_raw = res
                else:
                    iso, parsed_by = res
                    parsed_raw = None
            else:
                iso, parsed_by, parsed_raw = "", None, None

            name = extract_name_with_spacy(sentence) if _SPACY_AVAILABLE else extract_name_with_regex(sentence)
            cleaned = normalize_task_text(sentence, found)

            if _SPACY_AVAILABLE:
                try:
                    task = extract_task_with_spacy(cleaned)
                except Exception:
                    task = cleaned
            else:
                task = cleaned

            # If name found but task is a short verb like 'call' / 'email', append the name for clarity
            if name and re.match(r"^(call|email|text|message)\b", task.strip(), flags=re.IGNORECASE):
                # ensure person name appears
                if name.lower() not in task.lower():
                    task = f"{task.strip()} {name}".strip()

            task = make_task_brief(task, max_words=7)

            confidence = 0.25
            if iso:
                confidence = 0.95
            elif re.search(r"\b(by|due|deadline|left|remaining|due by|due on|submit|eod|eom|end of month|end of week)\b", found, flags=re.IGNORECASE):
                confidence = 0.7
            elif re.search(r"\b\d+\s+(?:days?|weeks?|months?)\b", found, flags=re.IGNORECASE):
                confidence = 0.5
            elif re.search(r"\b(one|two|three|four|five|six|seven|eight|nine|ten)\b", found, flags=re.IGNORECASE):
                confidence = 0.45

            extracted.append({
                "Name": name,
                "Task": task,
                "Detected Deadline": found.strip(),
                "Parsed Deadline": iso,
                "ParsedBy": parsed_by,
                "ParsedRaw": parsed_raw,
                "Match": found.strip(),
                "Deadline": human_deadline_display(iso, found.strip()),
                "Sentence": sentence,
                "Confidence": confidence,
            })

    if not extracted:
        return pd.DataFrame(columns=["Task", "Detected Deadline", "Parsed Deadline", "Sentence", "Confidence"])

    df = pd.DataFrame(extracted)

    parsed_nonempty = df["Parsed Deadline"].astype(str).str.strip() != ""
    df = df[(parsed_nonempty) | (df["Confidence"] >= 0.7)]

    df = df.sort_values(by=["Confidence"], ascending=False).drop_duplicates(subset=["Task", "Detected Deadline"])
    df = df.reset_index(drop=True)

    cols = [c for c in ["Name", "Task", "Deadline", "Parsed Deadline", "Detected Deadline", "Match", "ParsedBy", "Confidence", "Sentence"] if c in df.columns]
    df = df[cols]

    return df
import re
import pandas as pd
from datetime import datetime, timedelta
import dateparser
from typing import Optional

try:
    import spacy
    _SPACY_AVAILABLE = True
    _SPACY_NLP = None
except Exception:
    _SPACY_AVAILABLE = False
    _SPACY_NLP = None

def parse_date_from_phrase(phrase: str) -> Optional[tuple]:
    """Try parse a human date phrase into an ISO date string.

    Returns a tuple (ISO-date-string, method) where method is either
    'special' (custom rules) or 'dateparser'. Returns None when parsing fails.
    """
    if not phrase or not str(phrase).strip():
        return None

    text = str(phrase).strip().lower()
    try:
        m = re.search(r"end of (this|next)?\s*(week|month)", text)
        if m:
            which = m.group(1) or "this"
            unit = m.group(2)
            ref = pd.Timestamp.now().date()
            if which == "next":
                if unit == "week":
                    ref = ref + timedelta(days=7)
                else:
                    ref = ref + timedelta(days=31)

            if unit == "week":
                weekday = ref.weekday()
                days_to_sunday = 6 - weekday
                target = ref + timedelta(days=days_to_sunday)
            else:
                first_next = (pd.Timestamp(ref).replace(day=1) + pd.offsets.MonthBegin(1)).date()
                target = first_next - timedelta(days=1)

            raw = pd.Timestamp(target).isoformat()
            return (pd.Timestamp(target).date().isoformat(), "special", raw)

        if "eod" in text or "end of day" in text:
            m2 = re.search(r"(?:eod|end of day)\s*(?:on\s*)?(?P<dow>mon|tue|wed|thu|fri|sat|sun)\w*", text)
            if m2:
                dow = m2.group("dow")
                dt = dateparser.parse(dow, settings={"PREFER_DATES_FROM": "future"})
                if dt:
                    return (dt.date().isoformat(), "special", dt.isoformat())
            now_raw = pd.Timestamp.now().isoformat()
            return (pd.Timestamp.now().date().isoformat(), "special", now_raw)

        dt = dateparser.parse(phrase, settings={"PREFER_DATES_FROM": "future"})
        if dt:
            raw = dt.isoformat()
            return (dt.date().isoformat(), "dateparser", raw)

    except Exception:
        return None

    return None


def normalize_task_text(sentence: str, date_phrase: str) -> str:
    """Return a cleaned task description by removing the date phrase and cleanup."""
    s = sentence
    if date_phrase:
        s = re.sub(re.escape(date_phrase), "", s, flags=re.IGNORECASE)

    s = re.sub(r"\b(due|by|on|before|in|next|tomorrow|today)\b", "", s, flags=re.IGNORECASE)
    s = re.sub(r"[;:,]+", "", s)
    s = s.strip()
    return s if s else sentence.strip()


def extract_task_with_spacy(sentence: str) -> str:
    """Return a concise task string using spaCy NLP if available.

    Strategy:
    - Load a small English model lazily.
    - Prefer (VERB + direct object) or (ROOT + direct object) combinations.
    - Otherwise, return the largest noun-chunk or fallback to normalize_task_text.
    """
    global _SPACY_NLP
    if not _SPACY_AVAILABLE:
        return sentence.strip()

    if _SPACY_NLP is None:
        try:
            try:
                _SPACY_NLP = spacy.load("en_core_web_sm")
            except Exception:
                _SPACY_NLP = spacy.load("en")
        except Exception:
            return sentence.strip()

    doc = _SPACY_NLP(sentence)

    for token in doc:
        if token.pos_ in ("VERB", "AUX"):
            xcomp = [c for c in token.children if c.dep_ == "xcomp" and c.pos_ == "VERB"]
            if xcomp:
                v = xcomp[0]
                dobj = [c for c in v.children if c.dep_ in ("dobj", "obj", "pobj")]
                if dobj:
                    dobj_text = " ".join([t.text for t in dobj[0].subtree])
                    return f"{v.lemma_} {dobj_text}".strip()

            for child in token.children:
                if child.dep_ in ("dobj", "obj", "pobj"):
                    obj_text = " ".join([t.text for t in child.subtree])
                    return f"{token.lemma_} {obj_text}".strip()

    root = [t for t in doc if t.head == t][0] if any(t.head == t for t in doc) else None
    if root:
        subtree = " ".join([t.text for t in root.subtree])
        if len(subtree.split()) <= 10:
            return subtree.strip()

    chunks = list(doc.noun_chunks)
    if chunks:
        largest = max(chunks, key=lambda c: len(c.text))
        return largest.text.strip()

    return normalize_task_text(sentence, "")


def make_task_brief(text: str, max_words: int = 7) -> str:
    """Produce a short task phrase from a longer sentence or phrase.

    - strip common lead-in phrases
    - keep only first `max_words` words
    """
    if not text:
        return ""

    s = text.strip()
    s = re.sub(r"\b(we need to|we have to|we should|please|you should|let's|lets|i will|i'll|i need to|please|can you|could you)\b", "", s, flags=re.IGNORECASE)
    s = re.sub(r"^(to\s+)", "", s, flags=re.IGNORECASE)
    s = s.strip()
    parts = s.split()
    stops = {"the","a","an","to","for","our","your","my","this","that","please","kindly"}
    while parts and parts[0].lower() in stops:
        parts.pop(0)
    while parts and parts[-1].lower() in stops:
        parts.pop()

    if len(parts) <= max_words:
        return s
    return " ".join(parts[:max_words]) + "..."


def human_deadline_display(parsed_iso: str, detected_phrase: str) -> str:
    """Return a human-friendly deadline string.

    - If parsed_iso is present, prefer relative 'in X days' text when possible.
    - Otherwise return the original detected phrase trimmed.
    """
    if parsed_iso and parsed_iso.strip():
        try:
            d = pd.to_datetime(parsed_iso).date()
            days = (d - pd.Timestamp.now().date()).days
            if days < 0:
                return f"OVERDUE ({abs(days)} days ago)"
            if days == 0:
                return "today"
            if days == 1:
                return "in 1 day"
            return f"in {days} days"
        except Exception:
            pass

    if detected_phrase:
        s = detected_phrase.strip()
        if len(s) > 40:
            return s[:37] + "..."
        return s

    return "(unknown)"


def extract_name_with_spacy(sentence: str) -> str:
    """Return the first PERSON entity in a sentence using spaCy (if available).

    Returns empty string when not available or no PERSON entity found.
    """
    global _SPACY_NLP
    if not _SPACY_AVAILABLE:
        return ""

    if _SPACY_NLP is None:
        try:
            try:
                _SPACY_NLP = spacy.load("en_core_web_sm")
            except Exception:
                _SPACY_NLP = spacy.load("en")
        except Exception:
            return ""

    doc = _SPACY_NLP(sentence)
    for ent in doc.ents:
        if ent.label_ == "PERSON":
            return ent.text
    return ""


def extract_deadlines(text: str) -> pd.DataFrame:
    """Extract candidate deadline phrases and attempt to normalize to ISO dates.

    The function splits text into sentences, searches for date-like phrases
    (absolute and relative), parses them using dateparser, and returns a
    DataFrame with columns: Task, Detected Deadline (original phrase), Parsed Deadline, Sentence.
    """
    if not text or not text.strip():
        return pd.DataFrame(columns=["Task", "Detected Deadline", "Parsed Deadline", "Sentence"])

    sentences = re.split(r"(?<=[.!?\n])\s+", text.strip())
    patterns = [
        r"\b\d{1,2}\s+(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\b",  # 1 Jan
        r"\b\d{1,2}/\d{1,2}/\d{2,4}\b",
        r"\b(in\s+\d+\s+(?:days?|weeks?|months?|years?))\b",
        r"\b\d+\s+(?:days?|weeks?|months?|years?)\b",
        r"\b(one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|twenty)\s+(?:days?|weeks?|months?|years?)\b",
        r"\b(\d+\s+(?:days?|weeks?|months?|years?)\s+from\s+now)\b",
        r"\b(next\s+\w+)\b",
        r"\b(tomorrow|today|yesterday)\b",
        r"\b(by\s+[^\.\,;]+)"
    ]

    extra_patterns = [
        r"\b\d+\s+(?:days?|weeks?|months?|years?)\s+(?:left|remaining|to go)\b",
        r"\bdeadline\s+(?:in\s+)?\d+\s+(?:days?|weeks?)\b",
        r"\bdeadline\s+by\s+[^\.\,;]+",
    ]

    extracted = []

    for sentence in sentences:
        sentence = sentence.strip()
        if not sentence:
            continue

        matches = []
        for p in patterns:
            for m in re.finditer(p, sentence, flags=re.IGNORECASE):
                matches.append(m.group(0))

        for p in extra_patterns:
            for m in re.finditer(p, sentence, flags=re.IGNORECASE):
                matches.append(m.group(0))

        found_candidates = []
        seen = set()
        for mstr in matches:
            key = mstr.lower().strip()
            if key not in seen:
                seen.add(key)
                found_candidates.append(mstr)

        if not found_candidates:
            try_iso = parse_date_from_phrase(sentence)
            if try_iso:
                found_candidates.append(sentence)

        if not found_candidates:
            continue

        for found in found_candidates:
            res = parse_date_from_phrase(found)
            if res:
                if len(res) == 3:
                    iso, parsed_by, parsed_raw = res
                else:
                    iso, parsed_by = res
                    parsed_raw = None
            else:
                iso, parsed_by, parsed_raw = "", None, None

            name = extract_name_with_spacy(sentence) if _SPACY_AVAILABLE else ""
            cleaned = normalize_task_text(sentence, found)

            if _SPACY_AVAILABLE:
                try:
                    task = extract_task_with_spacy(cleaned)
                except Exception:
                    task = cleaned
            else:
                task = cleaned

            task = make_task_brief(task, max_words=7)

            confidence = 0.25
            if iso:
                confidence = 0.95
            elif re.search(r"\b(by|due|deadline|left|remaining|due by|due on|submit)\b", found, flags=re.IGNORECASE):
                confidence = 0.7
            elif re.search(r"\b\d+\s+(?:days?|weeks?|months?)\b", found, flags=re.IGNORECASE):
                confidence = 0.5
            elif re.search(r"\b(one|two|three|four|five|six|seven|eight|nine|ten)\b", found, flags=re.IGNORECASE):
                confidence = 0.45

            extracted.append({
                "Name": name,
                "Task": task,
                "Detected Deadline": found.strip(),
                "Parsed Deadline": iso,
                "ParsedBy": parsed_by,
                "ParsedRaw": parsed_raw,
                "Match": found.strip(),
                "Deadline": human_deadline_display(iso, found.strip()),
                "Sentence": sentence,
                "Confidence": confidence,
            })

    if not extracted:
        return pd.DataFrame(columns=["Task", "Detected Deadline", "Parsed Deadline", "Sentence", "Confidence"])

    df = pd.DataFrame(extracted)

    parsed_nonempty = df["Parsed Deadline"].astype(str).str.strip() != ""
    df = df[(parsed_nonempty) | (df["Confidence"] >= 0.7)]

    df = df.sort_values(by=["Confidence"], ascending=False).drop_duplicates(subset=["Task", "Detected Deadline"])
    df = df.reset_index(drop=True)

    cols = [c for c in ["Name", "Task", "Deadline", "Parsed Deadline", "Detected Deadline", "Match", "ParsedBy", "Confidence", "Sentence"] if c in df.columns]
    df = df[cols]

    return df
