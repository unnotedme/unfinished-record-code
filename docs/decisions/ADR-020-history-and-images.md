# ADR-020: History of rights page and openly licensed images

- Status: Accepted
- Date: 2026-12-22

## Context

The project lead asked for the timeline to become an interactive history that visitors can filter, illustrated with images about Canadian human rights, each with its source.

## Decision

- **The history** is built from the collection only: Acts that have an approved category and a year, later versions of those Acts, and the constitutional and court records. Each entry links to its record; descriptions are the laws' own long titles. Nothing is added from outside the collection (ADR-019).
- **Filters** (decade, category, kind of record) are a script added on top of a complete list: without JavaScript every entry is shown (ADR-017). The chosen filters are kept in the address so a view can be shared.
- **Jurisdiction and population group** are not separate filters: every record is federal for now, and the categories already name the groups concerned.
- **Images** come from Wikimedia Commons and must be in the public domain or under an open licence (CC0, CC BY, CC BY-SA, Open Government Licence – Canada). Each is shown with its caption, author, licence and a link to its Commons page, and all are listed on the Sources page. Copies are resized for the web and keep their licence. Their list and descriptions are in `research/history/images.json`; the build refuses an entry with missing credits.
- **No images of Indigenous people or communities** were chosen without a process agreed with those communities (CARE principles). Indigenous laws appear in the history without pictures.
- The site checker fails any image without a text description.

## Consequences

- Adding an image means adding the file and its credits to `research/history/`, then rebuilding.
- Images illustrate a subject; the Methods page says they are not evidence of what a law says.
