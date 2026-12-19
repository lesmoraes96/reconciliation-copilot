# 0002. A deterministic baseline before the LLM

**Status:** accepted

## Context
It is easy to ship an LLM feature that looks impressive in a demo and has never been compared with a simple alternative.

## Decision
Build a keyword-rule triager on the same tools first, and run it through the same evals. It runs in CI with no network and no key. Three cases are deliberately "hard": they need free-text understanding, and the baseline is expected to abstain on them (a test fails if it ever solves them, because that means the evals became too easy).

## Consequences
- The LLM has to earn its place: better on the hard cases, equal on safety.
- CI gates on the baseline and on the safety properties, so the harness itself cannot silently rot.
- Real LLM numbers need a key and are run on demand; they are not claimed in this repository.
