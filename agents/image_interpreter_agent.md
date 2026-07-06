# Image Interpreter Agent

Uses `skills/01_image_interpretation/SKILL.md`.

Input is the raw image or Static Maps URL. Output is `image_observations` with visual findings, confidence, evidence, and limitations.

This agent is the only place where visual facts such as vehicles, pedestrians, lane geometry, crossings, and markings should be inferred.
