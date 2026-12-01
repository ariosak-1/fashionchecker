"""The web page: pick a look (or add your own photo), press Search now,
and see matches sorted by the detail check. Daily results show here too."""
import html
import os
import threading
import queue

import gradio as gr
from PIL import Image

from finder import pipeline

LOOKS = pipeline.list_looks()
LABELS = {"exact": "Exact match", "same_collection": "Same collection", "unchecked": "Closest by image",
          "lookalike": "Lookalike", "no": "Not it"}

CSS = """
.cards{display:grid;grid-template-columns:repeat(auto-fill,minmax(180px,1fr));gap:14px}
.card{border:1px solid #e5ddd8;border-radius:6px;overflow:hidden;background:#fff;color:#17120f;text-decoration:none}
.card img{width:100%;aspect-ratio:4/5;object-fit:cover;display:block;background:#f4efec}
.card .b{padding:8px 10px;font-size:13px;line-height:1.4}
.tag{display:inline-block;font-size:12px;font-weight:600;padding:1px 7px;border-radius:99px;margin-bottom:4px}
.exact{background:#b8122b;color:#fff}.same_collection{background:#c9a227;color:#17120f}
.unchecked,.lookalike,.no{background:#eee;color:#444}
.muted{color:#6b625d}
"""


def esc(x):
    return html.escape(str(x or ""))


def render(rows):
    if not rows:
        return "<p class='muted'>No results yet. Press Search now.</p>"
    cards = []
    for r in rows[:80]:
        v = r.get("verdict", "unchecked")
        cards.append(
            f"<a class='card' href='{esc(r['url'])}' target='_blank' rel='noopener'>"
            f"<img src='{esc(r['image_url'])}' loading='lazy' referrerpolicy='no-referrer'>"
            f"<div class='b'><span class='tag {esc(v)}'>{esc(LABELS.get(v, v))}</span><br>"
            f"<b>{esc(r['source'])}</b> {esc(r.get('price'))}<br>{esc(r.get('title'))[:90]}"
            f"<br><span class='muted'>{esc(r.get('reason'))}</span>"
            f"<br><span class='muted'>Image match {r.get('score', 0):.2f} · found {esc(r.get('first_seen'))}</span></div></a>")
    return "<div class='cards'>" + "".join(cards) + "</div>"


def look_id(name):
    return next(k for k, v in LOOKS.items() if v == name)


def show_saved(name):
    return render(pipeline.saved_results(look_id(name)))


def search(name, photos):
    lid = look_id(name)
    extra = [Image.open(p).convert("RGB") for p in (photos or [])]
    q, lines = queue.Queue(), []

    def work():
        try:
            pipeline.run(lid, extra_refs=extra, log=q.put)
        except Exception as e:
            q.put(f"Search stopped: {type(e).__name__}: {e}")
        q.put(None)

    threading.Thread(target=work, daemon=True).start()
    yield "Starting…", show_saved(name)
    while True:
        msg = q.get()
        if msg is None:
            break
        lines.append(msg)
        yield "\n".join(lines[-14:]), gr.update()
    yield "\n".join(lines[-14:]), show_saved(name)


with gr.Blocks(css=CSS, title="Fashion Finder") as demo:
    gr.Markdown("## Fashion Finder\nFinds a specific archive piece for sale across resale sites, by photo.")
    with gr.Row():
        look = gr.Dropdown(list(LOOKS.values()), value=next(iter(LOOKS.values())), label="Piece to find")
        photos = gr.File(file_count="multiple", file_types=["image"], type="filepath",
                         label="Extra reference photos (optional)")
    go = gr.Button("Search now", variant="primary")
    status = gr.Textbox(label="Progress", lines=6, interactive=False)
    results = gr.HTML()
    go.click(search, [look, photos], [status, results])
    look.change(show_saved, look, results)
    demo.load(show_saved, look, results)

if __name__ == "__main__":
    pw = os.environ.get("FF_PASSWORD")
    demo.queue().launch(server_name="0.0.0.0", server_port=7860,
                        auth=(os.environ.get("FF_USER", "ari"), pw) if pw else None)
