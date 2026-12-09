"""Meta: what an image is (fruit, country, farm, date, ...). Export lays folders out by it; the GUI's project menu
lists it under Data.

Each image's meta is gathered from three settings of its source, later ones adding to earlier ones:
    meta        the same values for every image, e.g. {fruit: oranges, scene: day}
    path_meta   values read from the levels of its source path, e.g. "{company}/{farm}/{field}/{date}"
    lookups     values found from another field, e.g. {country: {from: company, values: {LDC: brazil}}}
and the source itself (where the image came from) is kept under "source".
"""


def path_fields(template, path):
    """Values read from a source path by a template of its first levels: {name} keeps that level under name, * skips
    it, levels past the template are ignored."""
    fields = {}
    for want, got in zip(template.strip("/").split("/"), path.strip("/").split("/")):
        if want.startswith("{") and want.endswith("}"):
            fields[want[1:-1]] = got
    return fields


def looked_up(fields, lookups):
    """Values found from other fields, e.g. the country of the company; a value the table lacks is left out."""
    found = {}
    for name, rule in lookups.items():
        value = rule["values"].get(fields.get(rule["from"]))
        if value is not None:
            found[name] = value
    return found


def of(source, meta=None, path_meta="", lookups=None):
    """An image's meta from its source (where it came from) and its source's meta settings."""
    fields = {**(meta or {}), **path_fields(path_meta, source.get("path", ""))}
    return {**fields, **looked_up(fields, lookups or {}), "source": source}
