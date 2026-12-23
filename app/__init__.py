"""The annotation app: a web page where people make collections and review the model's boxes (see README.md).

server.py serves the page and its API; jobs.py runs steps (fetch, filter, annotate, export) in the background.
The page is in web/: pages/ starts each page, components/ are its parts, editor/ is the canvas where boxes are
edited, api/ talks to the server, lib/ holds shared state and helpers.
"""
