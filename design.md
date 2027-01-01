> Ps: this file was written manually.

## Core idea
a lightweight offline web application that assists researchers while drafting research papers. 

## Problem addressed
when I'm writing down a paper draft, it's hard to track changes and remember what was the original text, what was deleted, and what was added. having an interface that tracks everything visually would spare me a lot of time and pain.

## Features
- uses markdown files to read and write
- handles scientific notations (LaTeX, Code snippets, etc.)
- supports importing figures
- save the draft as a PDF file
- convert the draft to a LaTeX script

## UI
- 2 panels (right/left OR up/down) with synchronized scrolling
- an horizontal menubar sticky at the top that shows:
    - create new file
    - open new file
    - delete file
    - save file as
    - commit new version
    - go back to an older version (revert)
    - change panel view (R/L <> U/D)
    - sync/unsync panels scrolling
    - save as PDF
    - save as LaTeX draft
-  track changes and draft versions:
    -  deletes in red
    -  addition in green
    -  edition in blue
    -  legacy in black
    -  commit changes
-  even tho it's a markdown, elements are organized as in a jupyter notebook: in blocks of markdown text, every block has a title which is the core idea of it