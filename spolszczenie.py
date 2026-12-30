#!/usr/bin/env python3
"""Narzędzia do spolszczenia Pathfinder: Wrath of the Righteous.

Tłumaczenia leżą w pl/*.json jako {klucz: {"src": skrót_oryginału, "pl": tekst}}.
Oryginalne teksty gry nie są zapisywane w repozytorium.
"""
import argparse
import collections
import hashlib
import json
import os
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PL_DIR = ROOT / "pl"
BACKUP_DIR = Path.home() / ".pathfinderpl"
SLOT = "deDE.json"  # podmieniamy niemiecki, więc angielski zostaje w grze nietknięty

BRACE = re.compile(r"\{[^{}]*\}")
ANGLE = re.compile(r"</?[A-Za-z][^<>]*>")


def die(msg):
    sys.exit(f"Błąd: {msg}")


def load(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as e:
        die(f"nie mogę odczytać {path}: {e}")


def save(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def table(data):
    """Słownik tekstów: albo pod kluczem "strings", albo na najwyższym poziomie."""
    t = data.get("strings", data) if isinstance(data, dict) else None
    if not isinstance(t, dict) or not any(text_of(v) is not None for v in t.values()):
        die("nieznany format pliku językowego")
    return t


def text_of(v):
    if isinstance(v, str):
        return v
    if isinstance(v, dict) and isinstance(v.get("Text"), str):
        return v["Text"]
    return None


def texts(data):
    out = {}
    for k, v in table(data).items():
        t = text_of(v)
        if t is not None and not k.startswith("$"):
            out[k] = t
    return out


def digest(s):
    return hashlib.sha256(s.encode("utf-8")).hexdigest()[:12]


def translations():
    out = {}
    for f in sorted(PL_DIR.glob("*.json")):
        for k, v in load(f).items():
            if k in out:
                die(f"klucz {k} powtarza się w {f.name}")
            out[k] = v
    return out


def tokens(s):
    """Znaczniki, które muszą przetrwać tłumaczenie.

    {mf|on|ona} i {count_form|...} są pomijane, bo polska odmiana różni się od angielskiej.
    """
    found = [t for t in BRACE.findall(s) if not t.lower().startswith(("{mf|", "{count_form|"))]
    return collections.Counter(found + ANGLE.findall(s))


def problems(src, pl):
    out = []
    a, b = tokens(src), tokens(pl)
    if a - b:
        out.append("brakuje: " + " ".join((a - b).elements()))
    if b - a:
        out.append("nadmiarowe: " + " ".join((b - a).elements()))
    if pl.count("{") != pl.count("}"):
        out.append("niedomknięty nawias klamrowy")
    for t in BRACE.findall(pl):
        if t.lower().startswith("{mf|") and t.count("|") != 2:
            out.append(f"zły znacznik rodzaju: {t}")
    if src.strip() and not pl.strip():
        out.append("puste tłumaczenie")
    return out


def evaluate(src, tr):
    """Dzieli tłumaczenia na dobre, nieaktualne (zmieniony oryginał) i błędne."""
    good, stale, bad = {}, [], {}
    for k, v in tr.items():
        if k not in src or v["src"] != digest(src[k]):
            stale.append(k)
        elif problems(src[k], v["pl"]):
            bad[k] = problems(src[k], v["pl"])
        else:
            good[k] = v["pl"]
    return good, stale, bad


def words(s):
    return len(ANGLE.sub(" ", BRACE.sub(" ", s)).split())


def cmd_stats(a):
    src = {k: t for k, t in texts(load(a.source)).items() if t.strip()}
    good, stale, bad = evaluate(src, translations())
    total, done = sum(map(words, src.values())), sum(words(src[k]) for k in good)
    uniq = sum(words(t) for t in set(src.values()))
    print(f"Teksty: {len(src)}, słowa: {total} (bez powtórzeń: {uniq})")
    print(f"Przetłumaczone: {len(good)} tekstów, {done} słów ({100 * done / max(total, 1):.1f}%)")
    print(f"Nieaktualne: {len(stale)}, z błędami: {len(bad)}")


def cmd_todo(a):
    src = texts(load(a.source))
    good, _, _ = evaluate(src, translations())
    rx = re.compile(a.match) if a.match else None
    out, seen, count = {}, set(), 0
    for k, t in src.items():
        if k in good or not t.strip() or t in seen:
            continue
        if (rx and not rx.search(t)) or (a.max_words and words(t) > a.max_words):
            continue
        if out and count + words(t) > a.limit:
            break
        seen.add(t)
        out[k] = {"en": t, "pl": ""}
        count += words(t)
    save(a.output, out)
    print(f"Zapisano {len(out)} tekstów ({count} słów) do {a.output}")


def cmd_import(a):
    src, work = texts(load(a.source)), load(a.work)
    if not re.fullmatch(r"[\w-]+", a.to):
        die("nazwa zbioru może mieć tylko litery, cyfry, - i _")
    by_text = collections.defaultdict(list)
    for k, t in src.items():
        by_text[t].append(k)
    target = PL_DIR / f"{a.to}.json"
    current = load(target) if target.exists() else {}
    elsewhere = set(translations()) - set(current)
    added, errors = 0, 0
    for k, v in work.items():
        if not v["pl"]:
            continue
        if src.get(k) != v["en"]:
            err = ["oryginał nie zgadza się z plikiem gry"]
        else:
            err = problems(v["en"], v["pl"])
        if err:
            errors += 1
            print(f"{k}: {'; '.join(err)}", file=sys.stderr)
            continue
        # Identyczne teksty dostają to samo tłumaczenie, o ile nie mają już własnego.
        # "same": false wyłącza to dla słów, których znaczenie zależy od miejsca.
        for same in by_text[v["en"]] if v.get("same", True) else [k]:
            if same in elsewhere or (same != k and same in current):
                continue
            current[same] = {"src": digest(v["en"]), "pl": v["pl"]}
            added += 1
    save(target, dict(sorted(current.items())))
    print(f"Dodano {added} wpisów do {target.name}, odrzucono {errors}")
    return 1 if errors else 0


def cmd_check(a):
    _, stale, bad = evaluate(texts(load(a.source)), translations())
    for k in stale:
        print(f"{k}: nieaktualne, oryginał się zmienił lub zniknął")
    for k, p in bad.items():
        print(f"{k}: {'; '.join(p)}")
    print(f"Nieaktualne: {len(stale)}, z błędami: {len(bad)}")
    return 1 if bad else 0


def build(source, output):
    data = load(source)
    t = table(data)
    good, stale, bad = evaluate(texts(data), translations())
    for k, pl in good.items():
        if isinstance(t[k], str):
            t[k] = pl
        else:
            t[k]["Text"] = pl
    save(output, data)
    print(f"Zbudowano {output}: {len(good)} polskich tekstów, reszta po angielsku"
          f" (pominięto {len(stale)} nieaktualnych, {len(bad)} błędnych)")


def cmd_build(a):
    build(a.source, a.output)


def localization_dir(game):
    game = Path(game).expanduser()
    if not game.is_dir():
        die(f"nie ma folderu {game}")
    hits = [p.parent for p in game.rglob("enGB.json") if p.parent.name == "Localization"]
    if len(hits) != 1:
        die(f"oczekiwałem jednego Localization/enGB.json w {game}, znalazłem {len(hits)}")
    return hits[0]


def file_hash(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def cmd_install(a):
    loc = localization_dir(a.game)
    target, marker = loc / SLOT, BACKUP_DIR / "zainstalowane.sha256"
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    ours = marker.exists() and target.exists() and marker.read_text().strip() == file_hash(target)
    if target.exists() and not ours:
        shutil.copy2(target, BACKUP_DIR / SLOT)
        print(f"Kopia oryginału: {BACKUP_DIR / SLOT}")
    out = ROOT / "build" / SLOT
    build(loc / "enGB.json", out)
    shutil.copyfile(out, target)
    marker.write_text(file_hash(target))
    print("Gotowe. W grze wybierz Options > Language > Deutsch.")


def cmd_restore(a):
    loc, backup = localization_dir(a.game), BACKUP_DIR / SLOT
    if not backup.exists():
        die("nie ma kopii oryginału; sprawdź pliki gry w Steam")
    shutil.copyfile(backup, loc / SLOT)
    (BACKUP_DIR / "zainstalowane.sha256").unlink(missing_ok=True)
    print("Przywrócono oryginalny plik niemiecki.")


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    s = p.add_subparsers(dest="cmd", required=True)

    def add(name, fn, help_):
        c = s.add_parser(name, help=help_)
        c.set_defaults(fn=fn)
        return c

    for name, fn, h in (("stats", cmd_stats, "postęp"), ("check", cmd_check, "kontrola znaczników")):
        add(name, fn, h).add_argument("source")
    c = add("todo", cmd_todo, "wybierz teksty do tłumaczenia")
    c.add_argument("source")
    c.add_argument("-o", "--output", default="robocze/partia.json")
    c.add_argument("--limit", type=int, default=3000, help="limit słów")
    c.add_argument("--max-words", type=int, help="tylko teksty do tylu słów")
    c.add_argument("--match", help="tylko teksty pasujące do wyrażenia")
    c = add("import", cmd_import, "wczytaj przetłumaczoną partię")
    c.add_argument("source")
    c.add_argument("work")
    c.add_argument("--to", required=True, help="nazwa zbioru w pl/")
    c = add("build", cmd_build, "zbuduj plik językowy")
    c.add_argument("source")
    c.add_argument("-o", "--output", default=f"build/{SLOT}")
    for name, fn, h in (("install", cmd_install, "zbuduj i wgraj do gry"),
                        ("restore", cmd_restore, "przywróć oryginał")):
        add(name, fn, h).add_argument("game", help="folder gry")
    a = p.parse_args(argv)
    return a.fn(a) or 0


if __name__ == "__main__":
    sys.exit(main())
