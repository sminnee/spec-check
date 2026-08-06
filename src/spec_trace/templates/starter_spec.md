# example/behaviour

> A starter spec file. Replace it with a real subsystem, and use its shape as the model: a
> title, a contract preamble, sections of related behaviours, and one keycode per bullet.
>
> No test cites these keycodes, so `spec-trace --warn` reports them as coverage gaps until you
> replace this file.

## Reading records

A short prose paragraph can introduce a section. Use it to explain why something works the way it
does, especially where a decision is not obvious.

- Records are returned in the order they were created. `[read-default-order]`
- An empty result set returns an empty list, not an error. `[read-empty-result]`
  - A request for a record that does not exist reports "not found". `[read-missing-record]`

## Writing records

- A record must have a name before it can be saved. `[write-requires-name]`
- Saving a record that already exists replaces it. `[write-replaces-existing]`
