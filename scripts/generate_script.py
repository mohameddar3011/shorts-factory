"""Step 1 - brainstorm a topic, score hooks, and write a timed Shorts script with Claude.

Output: build/script.json
    title, description, tags, hook, hook_score, topic, scenes[5-7] with visual_type per scene.

Dedup: recent topics/titles from data/history.json are sent to Claude as an avoid-list and
the result is fuzzy-matched against history; a near-duplicate is rejected and regenerated.
"""
from __future__ import annotations

import argparse
import difflib
import json
import random
import shutil
from typing import Any

import common as c

STEP = "script"
DEFAULT_NICHE = "Mind-blowing tech, science, and history facts"
# claude-sonnet-4-5 was retired on 2026-11-30; claude-sonnet-5-5 is the current Sonnet.
DEFAULT_MODEL = "claude-sonnet-5-5"
# Models that accept server-side refusal fallbacks (`fallbacks: "default"`).
FALLBACK_MODELS = {"claude-sonnet-5-5", "claude-opus-5-5", "claude-opus-5", "claude-fable-5-2", "claude-fable-5-1"}

STAT_SCHEMA = {
    "type": "object",
    "properties": {
        "value": {"type": "number"},
        "prefix": {"type": "string"},
        "suffix": {"type": "string"},
        "label": {"type": "string"},
        "decimals": {"type": "integer"},
        "bars": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {"label": {"type": "string"}, "value": {"type": "number"}},
                "required": ["label", "value"],
                "additionalProperties": False,
            },
        },
    },
    "required": ["value", "prefix", "suffix", "label", "decimals", "bars"],
    "additionalProperties": False,
}

SCENE_SCHEMA = {
    "type": "object",
    "properties": {
        "beat": {"type": "string"},
        "narration": {"type": "string"},
        "visual_type": {"type": "string", "enum": list(c.VISUAL_TYPES)},
        "on_screen_text": {"type": "string"},
        "emphasis_word": {"type": "string"},
        "pexels_query": {"type": "string"},
        "stat": STAT_SCHEMA,
        "est_seconds": {"type": "number"},
    },
    "required": [
        "beat", "narration", "visual_type", "on_screen_text",
        "emphasis_word", "pexels_query", "stat", "est_seconds",
    ],
    "additionalProperties": False,
}

SCRIPT_SCHEMA = {
    "type": "object",
    "properties": {
        "candidates": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "topic": {"type": "string"},
                    "hook": {"type": "string"},
                    "hook_score": {"type": "integer"},
                    "rationale": {"type": "string"},
                },
                "required": ["topic", "hook", "hook_score", "rationale"],
                "additionalProperties": False,
            },
        },
        "topic": {"type": "string"},
        "title": {"type": "string"},
        "description": {"type": "string"},
        "tags": {"type": "array", "items": {"type": "string"}},
        "hook": {"type": "string"},
        "hook_score": {"type": "integer"},
        "scenes": {"type": "array", "items": SCENE_SCHEMA},
    },
    "required": ["candidates", "topic", "title", "description", "tags", "hook", "hook_score", "scenes"],
    "additionalProperties": False,
}

SYSTEM = """You are the head writer of a faceless YouTube Shorts channel that is known for \
accurate, genuinely surprising facts and very high retention.

Process:
1. Brainstorm 5 candidate topics inside the niche. For each, write the opening hook line and \
score it 1-10 with this rubric: curiosity gap (would a scroller stop?), specificity (a concrete \
number, name, or object), surprise (contradicts what people assume), instant clarity (understood \
in under 2 seconds). Be a harsh critic: a 9-10 is rare.
2. Choose the strongest candidate that is NOT in the avoid-list, then write the full Short.

Script rules:
- 45-55 seconds spoken at a brisk pace: 160-185 words of narration in total, across 5-7 scenes (beats).
- Scene 1 is the hook: its narration IS the hook line (one or two short sentences, under 2.5 \
seconds spoken). No greetings, no "did you know", no "in this video".
- Then escalate: context -> the surprising mechanism -> a concrete number -> payoff. The last \
line should loop back to the hook or leave a crisp thought; never say "subscribe" or "like".
- Short, punchy spoken sentences. Write numbers the way they should be spoken \
("three hundred million", not "300,000,000").
- Accuracy is non-negotiable: only use facts that are well documented and that you are highly \
confident about. Round numbers conservatively. No myths, no speculation presented as fact.

Visual rules (visual_type per scene):
- "remotion_typography": animated kinetic text. on_screen_text = 2-6 punchy words (not the full \
sentence); emphasis_word = the single most important word from on_screen_text.
- "remotion_chart": a data callout. Fill stat.value with the key number (as a plain number), \
prefix/suffix (e.g. "$", "%", " km", "x"), stat.label (what the number means, max 6 words), \
decimals (0-2). Add 2-4 stat.bars comparing the number to familiar references (same unit) when \
that makes it hit harder, otherwise leave bars empty. Use at least one chart scene per Short.
- "pexels_stock": real stock footage. pexels_query = 1-3 concrete, filmable nouns that a stock \
site will have (e.g. "server room", "ocean waves", "old library"), never abstract ideas. Use 2-3 \
stock scenes per Short; never for the hook.
- For every scene still fill all fields: unused stat fields get value 0, empty strings, \
decimals 0 and no bars; unused pexels_query is an empty string.
- est_seconds = estimated spoken seconds of that scene's narration.

Metadata:
- title: max 70 characters, curiosity-driven, no hashtags, no clickbait lies.
- description: 2-3 sentences that add a bit of context or a source hint, no hashtags.
- tags: 8-15 lowercase search tags without '#'.
"""


# --------------------------------------------------------------------------- helpers
def recent_topics(history: dict[str, Any], limit: int = 60) -> list[str]:
    items: list[str] = []
    for run in reversed(history.get("runs", [])):
        for key in ("topic", "title"):
            value = run.get(key)
            if value and value not in items:
                items.append(value)
        if len(items) >= limit:
            break
    return items[:limit]


def is_duplicate(data: dict[str, Any], history: dict[str, Any], threshold: float = 0.8) -> str | None:
    new_keys = [c.normalize_text(data.get("topic", "")), c.normalize_text(data.get("title", ""))]
    for run in history.get("runs", []):
        for old in (run.get("topic", ""), run.get("title", "")):
            old_n = c.normalize_text(old)
            if not old_n:
                continue
            for new in new_keys:
                if new and difflib.SequenceMatcher(None, new, old_n).ratio() >= threshold:
                    return old
    return None


def build_prompt(niche: str, avoid: list[str], feedback: list[str]) -> str:
    parts = [f"Niche: {niche}"]
    if avoid:
        parts.append("Avoid-list (already published - do not repeat these topics or close variants):\n"
                     + "\n".join(f"- {t}" for t in avoid))
    if feedback:
        parts.append("Your previous attempt was rejected for these reasons - fix them:\n"
                     + "\n".join(f"- {f}" for f in feedback))
    # A random angle keeps consecutive runs from converging on the same few classics.
    angle = random.choice([
        "an everyday object with a hidden history", "a record-breaking number",
        "a misconception almost everyone believes", "an engineering feat",
        "a historical coincidence", "a phenomenon in space", "a strange property of the human body",
        "a forgotten invention", "a fact about scale (very big or very small)",
    ])
    parts.append(f"Optional inspiration angle for this run: {angle}.")
    parts.append("Write the Short now.")
    return "\n\n".join(parts)


def call_claude(prompt: str) -> dict[str, Any]:
    import anthropic

    model = c.env("ANTHROPIC_MODEL", DEFAULT_MODEL)
    effort = c.env("ANTHROPIC_EFFORT", "medium")
    output_config: dict[str, Any] = {"format": {"type": "json_schema", "schema": SCRIPT_SCHEMA}}
    if effort and effort.lower() != "none":
        output_config["effort"] = effort

    client = anthropic.Anthropic()
    request: dict[str, Any] = {
        "model": model,
        "max_tokens": 16000,
        "system": SYSTEM,
        "messages": [{"role": "user", "content": prompt}],
        "output_config": output_config,
    }
    use_fallbacks = c.env("ANTHROPIC_FALLBACKS", "default") != "off" and model in FALLBACK_MODELS
    try:
        if use_fallbacks:
            response = client.beta.messages.create(
                betas=["server-side-fallback-2026-07-01"], fallbacks="default", **request
            )
        else:
            response = client.messages.create(**request)
    except anthropic.AuthenticationError:
        c.fail(STEP, "Anthropic rejected the API key - check the ANTHROPIC_API_KEY secret.")
    except anthropic.NotFoundError:
        c.fail(STEP, f"model '{model}' was not found - check ANTHROPIC_MODEL.")
    except anthropic.RateLimitError:
        c.fail(STEP, "Anthropic rate limit hit even after automatic retries - try again later.")
    except anthropic.BadRequestError as exc:
        c.fail(STEP, f"Anthropic rejected the request: {exc}")
    except anthropic.APIStatusError as exc:
        c.fail(STEP, f"Anthropic API error {exc.status_code}: {exc}")
    except anthropic.APIConnectionError as exc:
        c.fail(STEP, f"could not reach the Anthropic API: {exc}")

    if response.stop_reason == "refusal":
        raise ValueError("the model declined this request (stop_reason=refusal)")
    if response.stop_reason == "max_tokens":
        raise ValueError("response hit max_tokens before the JSON was complete")
    text = next((b.text for b in response.content if b.type == "text"), None)
    if not text:
        raise ValueError("response contained no text block")
    c.log(STEP, f"model={response.model} in={response.usage.input_tokens} out={response.usage.output_tokens}")
    return json.loads(text)


def validate(data: dict[str, Any]) -> dict[str, Any]:
    """Normalise Claude's JSON and enforce the rules the schema cannot express."""
    scenes = data.get("scenes") or []
    if not 5 <= len(scenes) <= 7:
        raise ValueError(f"expected 5-7 scenes, got {len(scenes)}")
    words = sum(len(s["narration"].split()) for s in scenes)
    if not 140 <= words <= 210:
        raise ValueError(f"narration is {words} words; it must be 160-185 for a 45-55 second Short")

    for i, scene in enumerate(scenes):
        scene["narration"] = " ".join(scene["narration"].split())
        if not scene["narration"]:
            raise ValueError(f"scene {i + 1} has empty narration")
        vt = scene.get("visual_type")
        stat = scene.get("stat") or {}
        if vt == "remotion_chart" and not stat.get("value") and len(stat.get("bars") or []) < 2:
            vt = "remotion_typography"  # nothing to chart - degrade gracefully
        if vt == "pexels_stock" and (i == 0 or not scene.get("pexels_query", "").strip()):
            vt = "remotion_typography"  # the hook stays kinetic text for an instant read
        scene["visual_type"] = vt
        if not scene.get("on_screen_text", "").strip():
            scene["on_screen_text"] = " ".join(scene["narration"].split()[:5])
        stat.setdefault("bars", [])
        stat["bars"] = [b for b in stat["bars"] if b.get("label")][:4]
        stat["decimals"] = max(0, min(2, int(stat.get("decimals") or 0)))
        scene["stat"] = stat

    if not any(s["visual_type"] == "remotion_chart" for s in scenes):
        c.log(STEP, "warning: no chart scene in this script")

    title = data.get("title", "").replace("#shorts", "").replace("#Shorts", "").strip().strip('"')
    if not title:
        raise ValueError("empty title")
    data["title"] = title[:90]
    tags: list[str] = []
    for tag in data.get("tags", []):
        tag = tag.strip().lstrip("#").lower()
        if tag and tag not in tags:
            tags.append(tag)
    data["tags"] = tags[:15]
    data["hook_score"] = int(data.get("hook_score") or 0)
    data["word_count"] = words
    return data


def offline_script() -> dict[str, Any]:
    sample = c.DATA / "sample_script.json"
    c.require(sample, STEP, "sample script for offline dry runs")
    return c.read_json(sample)


# --------------------------------------------------------------------------- main
def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true", help="use data/sample_script.json instead of Claude")
    parser.add_argument("--online", action="store_true",
                        help="call Claude even without ANTHROPIC_API_KEY (e.g. after `ant auth login`)")
    args = parser.parse_args(argv)
    c.load_dotenv()

    if c.BUILD.exists():
        shutil.rmtree(c.BUILD)
    c.BUILD.mkdir(parents=True)

    has_credentials = bool(c.env("ANTHROPIC_API_KEY") or c.env("ANTHROPIC_AUTH_TOKEN")) or args.online
    if args.offline or c.env_bool("OFFLINE_SCRIPT") or (not has_credentials and c.is_dry_run()):
        c.log(STEP, "OFFLINE: using data/sample_script.json (no Anthropic credentials or --offline)")
        data = validate(offline_script())
        data["source"] = "offline-sample"
        c.write_json(c.SCRIPT_JSON, data)
        return 0
    if not has_credentials:
        c.fail(STEP, "ANTHROPIC_API_KEY is not set (set DRY_RUN=true to use the offline sample script)")

    niche = c.env("NICHE_TOPIC", DEFAULT_NICHE)
    min_score = int(c.env_float("MIN_HOOK_SCORE", 7))
    history = c.load_history()
    avoid = recent_topics(history)
    feedback: list[str] = []
    best: dict[str, Any] | None = None

    for attempt in range(1, 4):
        c.log(STEP, f"attempt {attempt}: niche='{niche}' model={c.env('ANTHROPIC_MODEL', DEFAULT_MODEL)}")
        try:
            data = validate(call_claude(build_prompt(niche, avoid, feedback)))
        except (ValueError, KeyError, json.JSONDecodeError) as exc:
            c.log(STEP, f"rejected: {exc}")
            feedback.append(str(exc))
            continue

        dup = is_duplicate(data, history)
        if dup:
            c.log(STEP, f"rejected: too similar to a published Short ('{dup}')")
            feedback.append(f"'{data['title']}' is too close to the already published '{dup}'. Pick a different topic.")
            avoid.insert(0, data["topic"])
            continue
        if data["hook_score"] < min_score:
            c.log(STEP, f"hook scored {data['hook_score']} < {min_score}; regenerating")
            feedback.append(f"hook '{data['hook']}' only scored {data['hook_score']}/10; find a stronger topic.")
            if best is None or data["hook_score"] > best["hook_score"]:
                best = data
            continue
        best = data
        break

    if best is None:
        c.fail(STEP, "could not produce a valid script after 3 attempts")
    best["niche"] = niche
    best["source"] = "claude"
    c.write_json(c.SCRIPT_JSON, best)
    c.log(STEP, f"'{best['title']}' hook={best['hook_score']}/10 scenes={len(best['scenes'])} words={best['word_count']}")
    for i, s in enumerate(best["scenes"], 1):
        c.log(STEP, f"  {i}. [{s['visual_type']}] {s['narration'][:70]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
