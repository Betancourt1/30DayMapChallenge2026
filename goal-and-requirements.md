---
id: 30-day-map-challenge
type: goal-and-requirements
status: active
title: 30 Day Map Challenge
---

# 30 Day Map Challenge

Create maps for the 30 Day Map Challenge.

## Overview

A personal map-making project for the 30 Day Map Challenge, focused on data, scripts, and finished map outputs rather than a portfolio website.

## Capabilities

- Organize the November 2026 contributions by challenge day and official theme.
- Provide a concrete map concept at a relevant geographic scale and a visual brief for each day, with
  source guidance, processing steps, and clearly labeled Python starters rather
  than claiming finished map generation.
- Support explicit public-data acquisition, local caching with provenance, and
  offline raw-input checks without fabricating missing or human-authored data.
- Build auditable day-specific datasets from public sources, retaining originals,
  review cases, provenance and explicit spatial assumptions; Day 01 prepares the
  SIC/RNBP library directory without certifying location accuracy or current operation.
- Retain the Python scripts or notebooks used to prepare data and create each map.
- Record data sources and reproduction steps alongside each map so the work can be revisited.
- Export finished maps as standalone outputs once their daily rendering work is
  implemented; Day 01 has a selected standalone HTML/SVG renderer, while the
  remaining daily hooks are starters. The requested Day 01 PNG is retained;
  intermediate HTML is not.
- Preserve special prompts requiring a timed attempt, prompting-only work, human
  collaboration, an unfamiliar tool, or an analogue final artifact.

The shared starter boundary is documented in `scripts/SPEC.md`
(`daily-map-starter-workflow`); each day's `MAP.md` owns its visual/data decisions.

## Non-Goals

- Build a portfolio website.

## Tech Notes

Use Python scripts or notebooks for data preparation and map creation.

Manage the local environment and dependencies with uv, with Python 3.12 pinned
for the project. Python 3.12 is already available locally and provides a
conservative compatibility baseline for mapping libraries; choose those
libraries as individual maps require them.
