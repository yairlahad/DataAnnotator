"""The review GUI: a local web page to inspect the model's boxes and fix them fast.

    server.py    the JSON API over every collection; serves the pages
    jobs.py      steps (fetch, annotate) run from the page, each as its own process
    home.html    the collections page        home.js     its list and the New collection form
    index.html   the review page layout   style.css   the look of both
    main.js      start                    state.js    shared state, view choices, server calls, option buttons
    api.js       images: load and save    canvas.js   image, boxes, zoom, what is under the mouse
    edit.js      changing boxes, mouse    panels.js   top bar number, image panel, image table, tooltips
    controls.js  keys and buttons         modal.js    dialogs: ×, click outside, Esc (both pages)
"""
