# GUI

Pages in the browser to make collections and to check the model's boxes and fix them. The model does most of
the work; you correct what it got wrong and approve the rest.

    make serve                   # the collections page at http://localhost:8000
    make serve <collection>      # straight to that collection's review page

## Collections page

Every collection with its source, what it is used for (Pool or Test) and how many images are done; click one to
review it.
- **New collection**: a MinIO link or a folder on this computer (Browse opens the folder dialog), a name, media,
  task (OD; Segmentation later), fruit, Pool or Test, and for a video how many frames per second to keep. Its images are brought in and the model draws boxes;
  the line shows how far it is, and it opens when ready. Closing the page does not stop it.
- **Frames** (on hover): for a video, change the frames kept per second (new frames are added and
  annotated; frames no longer picked are removed, with any work done on them) and turn the image filters on or off.
- **Delete** (on hover): the collection's config and review work go; the images on disk stay.
- **Exported**: shown after its progress once exported; hover it for who exported it, when, and how.

## How to review

1. **Pick an image** from the table on the right. Images the model was least sure about come first
   (the Doubt column); click a column name to sort by it, or search by name.
2. **Check its boxes.** Grey boxes are the model's, not checked yet. Press Tab to jump to the next one,
   lowest confidence first, or double-click a box to zoom to it.
3. **Fix what is wrong**:
   - wrong size or place: drag its edges, corners or inside, or nudge it with the arrow keys;
   - not a fruit: press Del to remove it;
   - a fruit was missed: press N and drag a new box around it.
4. **Approve** a box with E, or press **Complete** when the image is right: every box still unchecked or
   adjusted is approved and the image is marked done. Move on with → (next) or ← (previous).

Every change is saved as you make it (Ctrl+S saves again). Undo and redo are on the left tool bar.

5. **Export** (top right) when every image is done: into the training data, or again later (replace it, or a new
   folder beside it). **Complete all** next to it completes every image still in review at once.

## What you see

- **Box colours**: grey unchecked, orange adjusted by a person, green approved, red dashed removed.
- **Collection** (top left, `Collections / <name>`): Collections goes back to the list; the name opens what the
  collection holds: images done and deleted, formats, resolutions, its source, video duration and frame picking,
  where it is saved, who edited, and what the images are (farm, date, drone, segments ...).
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

This page talks to the collection only through a small web API (`server.py`), so another tool can replace it
by using the same calls:

    GET    /api/collections               every collection with its progress, the fruits and frame rates offered
    POST   /api/collections               make one: {"source", "name", "media", "fruit", "part", "per_second", "filters"}
    DELETE /api/collections/<name>        delete it (its images stay)
    POST   /api/collections/<name>/prepare  its frame rate and filters: {"per_second": 1, "filters": {"blur": false}}
    GET    /api/folders?path=<folder>     the folders in it, to pick a source

    Under /api/collections/<name>:
    GET    /config                 classes and the reviewer's name
    GET    /about                  what the collection holds (its menu)
    GET    /images                 every image: name, size, box count, doubt, status
    GET    /images/<id>            one image with its boxes
    GET    /images/<id>/row        its line of the image table
    GET    /images/<id>/file       the image itself
    PUT    /images/<id>            save the image's boxes and status: {"annotations": [...], "status": "todo" | "done"}
    DELETE /images/<id>            mark the image deleted: out of review and export, its record kept
    POST   /images/<id>/restore    a deleted image back in review

Changes answer 409 while a step (fetch, annotate) runs on that collection.

A box is as in `core/schema.py`. The page's own files are listed in `__init__.py`.
