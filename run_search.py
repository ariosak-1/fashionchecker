"""Runs a search (from the page's button or the daily schedule).
Usage: python run_search.py [look_id|all]"""
import sys

from finder import notify, pipeline

target = sys.argv[1] if len(sys.argv) > 1 else "all"
looks = pipeline.list_looks()
for look_id, name in looks.items():
    if target in ("all", "", look_id):
        notify.send(name, pipeline.run(look_id))
