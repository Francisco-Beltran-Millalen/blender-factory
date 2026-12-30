"""What parts.py must refuse.  python3 parts/test_parts.py     (from anywhere, about 5 s; it does not touch approved.json)"""
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
wrong = 0


def run(approved, *order):
    r = subprocess.run([sys.executable, os.path.join(HERE, "parts.py"), *order], capture_output=True, text=True, env=dict(os.environ, APPROVED=approved))
    return r.returncode, r.stdout + r.stderr


def that(good, text):
    global wrong
    wrong += not good
    print("ok   " if good else "FAIL ", text)


with tempfile.TemporaryDirectory() as folder:
    book = os.path.join(folder, "approved.json")
    code, out = run(book, "approve", "tiefling", "leg")
    that(code and "approve first: torso" in out and not os.path.exists(book), "a leg is not approved before its torso")
    code, out = run(book, "approve", "tiefling", "torso", "--note", "test")
    that(not code and "torso" in json.load(open(book))["tiefling"], "a sound torso is approved")
    code, out = run(book, "status", "tiefling")
    that("next: arm" in out, "the next part is the arm")
    code, out = run(book, "approve", "tiefling", "leg")
    that(not code and "Still open" in out, "a warning does not stop the user, and is told")
    kept = json.load(open(book))
    kept["tiefling"]["torso"]["stamp"] = "another"
    json.dump(kept, open(book, "w"))
    code, out = run(book, "status", "tiefling")
    that("CHANGED" in out and "next: torso" in out, "a torso that changed after its approval shows up")
    code, out = run(book, "approve", "tiefling", "arm")
    that(code and "approve first: torso" in out, "and stops the parts that hang from it")
    code, out = run(book, "approve", "lizard", "hair")
    that(code and "has no hair" in out, "a part that the character does not have")
sys.exit(bool(wrong))
