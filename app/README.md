# App

Collect images from a source, let a model annotate them, manually verify and correct the annotations,
and export them to train or test models. It runs locally.

## Collections

A collection gathers the images of one or more sources, such as MinIO flights or local folders, so they can be annotated together.

Videos are cut into images called **Frames** at a chosen rate, and some frames can be filtered out first.

A model then annotates every image automatically, so people only need to verify and refine its boxes.

<p align="center"><img src="docs/new-collection.png" alt="New collection: its source, what the images are, frame picking and filters" width="480"></p>

Open a collection to start reviewing it.

## Reviewing

Reviewing is a manual step which makes every image's annotations correct before they are exported to be used on a model.

Each annotation is a box around one object in the image, such as a fruit, so reviewing an image means checking its
boxes one by one.

A box starts **Unchecked**, as the model drew it. If it needs improvement, you move or resize it and it becomes **Adjusted**.

Every box then ends either **Approved**, if it is right, or **Removed**, if it is wrong. You also draw a box for
anything the model missed. Completing an image approves every box not removed.

<p align="center"><a href="docs/review.jpg"><img src="docs/review.jpg" alt="An image in review: unchecked (grey), adjusted (orange), approved (green) and removed (red, dashed) boxes" width="760"></a></p>

When all images are completed, the collection can be exported. To export earlier, switch on **Export only approved frames** in
the Export window: images still in review stay out until you export again.

## Getting started

Run `make serve` and open http://localhost:8000, or `make serve <collection>` to go straight to one collection.

## API

Everything the page does goes through this web API, so a script or another annotation tool can do the same without
the page: list collections, read their images and boxes, and save reviewed ones.

    GET    /api/collections                  the collections, and the choices for a new one
    POST   /api/collections                  make one
    PATCH  /api/collections/<name>           edit it: name (before its first export), description, sources, frame
                                             rate, filters, annotator
    DELETE /api/collections/<name>           delete one

    Under /api/collections/<name>:
    GET    /settings               what it was made with
    GET    /images                 its images, with doubt and status
    GET    /images/<id>            one image with its boxes (/file: the picture)
    PUT    /images/<id>            save its boxes, status and threshold
    DELETE /images/<id>            delete it (/restore brings it back)
