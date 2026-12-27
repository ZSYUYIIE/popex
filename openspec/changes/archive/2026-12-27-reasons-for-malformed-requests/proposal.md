# Malformed requests get a reason

## Why

A program that talks to PopEx and sends something malformed was often answered with "Internal Server Error" (#705). A sweep over all addresses, with half an emoji, bytes that are no text, a number that is none, endless nesting and a file in place of JSON, gave 83 such answers. Nearly all have one cause: the refusal repeats what was sent, and what was sent cannot always be written as JSON.

## What changes

- A refused request is answered with status 422, the field and the reason, and no longer repeats what was sent.
- A name with half an emoji is refused with a sentence.
