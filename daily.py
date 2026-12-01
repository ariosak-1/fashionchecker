"""Daily run (GitHub Actions): search every look, save, send alerts."""
from finder import notify, pipeline

for look_id, name in pipeline.list_looks().items():
    new = pipeline.run(look_id)
    notify.send(name, new)
