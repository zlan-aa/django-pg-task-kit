#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Static verifier for the Django+DRF ticket API task kit.

Usage:
    python static_check.py --root workspace   # expected: FAIL (2 defects present)
    python static_check.py --root solution    # expected: PASS

Checks (pattern-level; behaviour is asserted by the pytest suite in this dir):
  S1  list view batches FK access: get_queryset uses select_related AND
      prefetch_related (tokens searched in comment-stripped code)
  S2  multi-table write guarded: perform_create wraps the ticket/event/counter
      writes in a transaction.atomic block (AST-level, decorator or with-block)
  S3  models intact: Member / Ticket / StatusEvent exist, FK related_name
      'status_events' preserved (regression surface)
  S4  serializer contract intact: submitter_name / event_count / note fields
      still exposed (API responses must stay compatible)
  S5  routes & tooling intact: ticket list/detail routes, config urls include,
      seed_demo management command present
"""
import argparse
import ast
import io
import os
import re
import sys

FAILS = []
PASSES = []


def check(cid, desc, ok, detail=""):
    if ok:
        PASSES.append(cid)
        print("[PASS] {} {}".format(cid, desc))
    else:
        FAILS.append(cid)
        print("[FAIL] {} {} {}".format(cid, desc, ("- " + detail) if detail else ""))


def read(path):
    with io.open(path, "r", encoding="utf-8") as f:
        return f.read()


def strip_comments(source):
    """Remove # comments so S1 cannot be gamed by mentioning tokens in comments."""
    out = []
    for line in source.splitlines():
        # crude but effective for this codebase: cut at first # outside quotes
        in_str = None
        cut = len(line)
        for i, ch in enumerate(line):
            if in_str:
                if ch == in_str:
                    in_str = None
            elif ch in ('"', "'"):
                in_str = ch
            elif ch == "#":
                cut = i
                break
        out.append(line[:cut])
    return "\n".join(out)


def find_class(tree, name):
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef) and node.name == name:
            return node
    return None


def find_method(cls_node, name):
    for node in ast.walk(cls_node):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == name:
            return node
    return None


def contains_write_call(node):
    """True if the AST subtree contains a .save() / .create() call."""
    for n in ast.walk(node):
        if isinstance(n, ast.Call):
            f = n.func
            if isinstance(f, ast.Attribute) and f.attr in ("save", "create"):
                return True
            if isinstance(f, ast.Name) and f.id in ("save", "create"):
                return True
    return False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True, help="path to workspace/ or solution/")
    args = ap.parse_args()
    root = os.path.abspath(args.root)

    def p(*parts):
        return os.path.join(root, *parts)

    if not os.path.isdir(root):
        print("[FAIL] root dir not found:", root)
        sys.exit(2)

    # S1 batching in list queryset
    try:
        views_code = strip_comments(read(p("tickets", "views.py")))
        ok = "select_related" in views_code and "prefetch_related" in views_code
        check("S1", "list view batches FK access (select_related + prefetch_related)", ok)
    except Exception as e:
        check("S1", "views.py readable", False, str(e))

    # S2 perform_create guarded by transaction.atomic (AST-level)
    try:
        tree = ast.parse(read(p("tickets", "views.py")))
        views_cls = find_class(tree, "TicketListCreate")
        if views_cls is None:
            check("S2", "TicketListCreate class present", False, "class not found")
        else:
            method = find_method(views_cls, "perform_create")
            if method is None:
                check("S2", "perform_create present", False, "method not found")
            else:
                guarded = False
                detail = "no atomic guard found"
                # decorator form: @transaction.atomic
                for dec in method.decorator_list:
                    if (isinstance(dec, ast.Attribute) and dec.attr == "atomic") or \
                       (isinstance(dec, ast.Name) and dec.id == "atomic"):
                        guarded = True
                # with-block form: with transaction.atomic():
                for node in ast.walk(method):
                    if isinstance(node, (ast.With, ast.AsyncWith)):
                        for item in node.items:
                            ctx = item.context_expr
                            if isinstance(ctx, ast.Call) and isinstance(ctx.func, ast.Attribute) \
                               and ctx.func.attr == "atomic":
                                if contains_write_call(node):
                                    guarded = True
                ok = guarded and "transaction.atomic" in views_code
                check("S2", "perform_create writes guarded by transaction.atomic", ok, detail)
    except Exception as e:
        check("S2", "views.py AST parse", False, str(e))

    # S3 models intact
    try:
        models = read(p("tickets", "models.py"))
        ok = ("class Member" in models and "class Ticket" in models
              and "class StatusEvent" in models
              and "related_name='status_events'" in models)
        check("S3", "models Member/Ticket/StatusEvent with status_events relation intact", ok)
    except Exception as e:
        check("S3", "models.py readable", False, str(e))

    # S4 serializer contract intact
    try:
        ser = read(p("tickets", "serializers.py"))
        ok = ("class TicketSerializer" in ser and "submitter_name" in ser
              and "event_count" in ser and "note" in ser)
        check("S4", "serializer contract (submitter_name/event_count/note) intact", ok)
    except Exception as e:
        check("S4", "serializers.py readable", False, str(e))

    # S5 routes & tooling intact
    try:
        urls = read(p("tickets", "urls.py"))
        config_urls = read(p("config", "urls.py"))
        seed_exists = os.path.isfile(p("tickets", "management", "commands", "seed_demo.py"))
        ok = ("tickets/" in urls and "<int:pk>/" in urls
              and "tickets.urls" in config_urls and seed_exists)
        check("S5", "routes + seed command intact", ok,
              "" if seed_exists else "seed_demo.py missing")
    except Exception as e:
        check("S5", "urls readable", False, str(e))

    print("\nsummary: {} passed, {} failed".format(len(PASSES), len(FAILS)))
    sys.exit(0 if not FAILS else 1)


if __name__ == "__main__":
    main()
