"""The review GUI: a local web page to inspect the model's boxes and fix them fast.

    server.py    the JSON API over the project; serves the page
    index.html   the page layout          style.css   its look
    main.js      start                    state.js    shared state, view choices kept in the browser
    api.js       server calls             canvas.js   image, boxes, zoom, what is under the mouse
    edit.js      changing boxes, mouse    panels.js   top bar number, image panel, image table, tooltips
    controls.js  keys and buttons
"""
