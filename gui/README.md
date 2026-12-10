# Review GUI

A page in the browser for checking the model's boxes and fixing them. The model does most of the work;
you correct what it got wrong and approve the rest.

    make serve CONFIG=configs/<project>.yaml      # then open http://localhost:8000

## How to use

1. **Pick an image** from the table on the right. Images the model was least sure about come first
   (the Doubt column); click a column name to sort by it, or search by name.
2. **Check its boxes.** Grey boxes are the model's, not checked yet. Press Tab to jump to the next one,
   lowest confidence first, or double-click a box to zoom to it.
3. **Fix what is wrong**:
   - wrong size or place: drag its edges, corners or inside, or nudge it with the arrow keys;
   - not a fruit: press Del to remove it;
   - a fruit was missed: press N and drag a new box around it.
4. **Approve** a box with E, or press **Complete** when the image is right: every box still unchecked or
   adjusted is approved and the image is marked done. Move on with F (next) or D (previous).

Every change is saved as you make it (Ctrl+S saves again). Undo and redo are on the left tool bar.

## What you see

- **Box colours**: grey unchecked, orange adjusted by a person, green approved, red dashed removed.
- **Project** (top left, next to the name): click it for the project's images, folders and who edited.
- **Image panel** (top right): the open image's name and status, Delete and Complete, and its boxes counted by colour.
  Click a count to list those boxes; removed boxes can be restored from there. Click the name to find it in the table.
  History shows who worked on the image and when: one line per person per day.
- **Image table**: Boxes, Doubt (0-100: how much the image still needs a look) and Status
  (new, editing, done, deleted). Deleted images are listed only under the Deleted filter, where they can be
  restored. Hover a column name for what it means.
- **Tool bar** (left): select, draw, fit the image, show removed boxes, show confidence, undo, redo,
  and Shortcuts at the bottom, where every key can be changed.

Your view choices and shortcuts are kept in your browser. Your name on each change comes from the
config's `user`, or else your computer login.

## Using another GUI

This page talks to the project only through a small web API (`server.py`), so another tool can replace it
by using the same calls:

    GET  /api/config               classes and the reviewer's name
    GET  /api/images               every image: name, size, box count, doubt, status
    GET  /api/images/<id>          one image with its boxes
    GET  /api/images/<id>/file     the image itself
    PUT  /api/images/<id>          save the image's boxes and status: {"annotations": [...], "status": "todo" | "done"}
    DELETE /api/images/<id>        mark the image deleted: out of review and export, its record kept
    POST /api/images/<id>/restore  a deleted image back in review

A box is as in `core/schema.py`. The page's own files are listed in `__init__.py`.
