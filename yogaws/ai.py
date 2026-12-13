"""All Claude API calls: extracting events from page text, finding missing studio
websites, and the monthly web-search sweep."""
from __future__ import annotations

import json
import time

EVENT_SCHEMA = {
    "type": "object",
    "properties": {
        "events": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "title": {"type": "string"},
                    "start_date": {"type": "string", "description": "YYYY-MM-DD"},
                    "end_date": {"type": "string", "description": "YYYY-MM-DD, same as start if one day"},
                    "time": {"type": "string", "description": "e.g. '2:00-4:30 PM', or ''"},
                    "category": {"type": "string", "enum": [
                        "workshop", "retreat", "teacher training", "series/course",
                        "sound bath / meditation", "kirtan / music", "community / social",
                        "other special event"]},
                    "teacher": {"type": "string"},
                    "price": {"type": "string"},
                    "venue": {"type": "string", "description": "Studio or venue name"},
                    "town": {"type": "string"},
                    "url": {"type": "string", "description": "Registration/details link if present, else ''"},
                    "summary": {"type": "string", "description": "One sentence, max 25 words"},
                },
                "required": ["title", "start_date", "category", "summary"],
            },
        }
    },
    "required": ["events"],
}

RECORD_TOOL = {
    "name": "record_events",
    "description": "Record every qualifying upcoming yoga-related special event found.",
    "input_schema": EVENT_SCHEMA,
}

EXTRACT_PROMPT = """Today is {today}. Below is text scraped from the website of "{studio}" ({town}).

List every special event in the window {start} to {end}: workshops, retreats, teacher trainings,
immersions, multi-week series or courses, sound baths, kirtan, meditation events, masterclasses,
community events, and anything else that is not part of the regular weekly class timetable.
Be broad about special events, but EXCLUDE the regular class timetable: any class that repeats weekly (e.g. 'Vinyasa Flow', 'Hot Power', 'CSX', 'Yin', 'Sculpt', 'Gentle Yoga' on a schedule), class packs, memberships, intro offers and free-week promos. A one-off themed or special class (e.g. a solstice flow, a workshop-length class with a guest teacher) counts. When unsure whether something is a regular class, leave it out.
If no year is shown, infer the next occurrence after today. Skip anything outside the window.
Use full absolute URLs when a link is shown. If there are none, call record_events with an empty list.

--- PAGE TEXT ---
{text}
"""


class AI:
    def __init__(self, cfg: dict):
        import anthropic
        self.client = anthropic.Anthropic(timeout=180.0, max_retries=2)
        self.extract_model = cfg["models"]["extract"]
        self.search_model = cfg["models"]["search"]
        self.web_tool = {"type": cfg.get("web_search_tool", "web_search_20250305"),
                         "name": "web_search", "max_uses": 6}
        self.usage = {"input_tokens": 0, "output_tokens": 0, "web_searches": 0}

    # ---------- helpers ----------
    def _call(self, **kw):
        for attempt in range(4):
            try:
                resp = self.client.messages.create(**kw)
                u = resp.usage
                self.usage["input_tokens"] += u.input_tokens
                self.usage["output_tokens"] += u.output_tokens
                stu = getattr(u, "server_tool_use", None)
                if stu is not None:
                    self.usage["web_searches"] += getattr(stu, "web_search_requests", 0) or 0
                return resp
            except Exception as e:  # rate limits / overloads: back off and retry
                status = getattr(e, "status_code", None)
                if attempt == 3 or (status and status < 500 and status != 429):
                    raise
                print(f"  API error ({e.__class__.__name__}), retrying…")
                time.sleep(10 * (attempt + 1))

    @staticmethod
    def _tool_input(resp, name):
        for block in resp.content:
            if getattr(block, "type", "") == "tool_use" and block.name == name:
                return block.input
        return None

    def _search_loop(self, messages, tools, final_tool, max_tokens=4096):
        """Run a web-search conversation until the model calls final_tool."""
        for _ in range(6):
            resp = self._call(model=self.search_model, max_tokens=max_tokens,
                              tools=tools, messages=messages)
            out = self._tool_input(resp, final_tool)
            if out is not None:
                return out
            messages = messages + [{"role": "assistant", "content": resp.content}]
            if resp.stop_reason == "pause_turn":
                continue
            messages.append({"role": "user",
                             "content": f"Now call {final_tool} with what you found."})
        return None

    # ---------- public ----------
    def extract_events(self, studio, town, text, today, start, end):
        resp = self._call(
            model=self.extract_model, max_tokens=4096,
            tools=[RECORD_TOOL], tool_choice={"type": "tool", "name": "record_events"},
            messages=[{"role": "user", "content": EXTRACT_PROMPT.format(
                today=today, studio=studio, town=town, start=start, end=end, text=text)}],
        )
        data = self._tool_input(resp, "record_events") or {}
        return data.get("events", [])

    def resolve_studio(self, name, town, country):
        """Find a studio's official website, events page and Instagram handle."""
        tool = {
            "name": "record_studio",
            "description": "Record the studio's links. Use '' for anything not found.",
            "input_schema": {
                "type": "object",
                "properties": {
                    "website": {"type": "string"},
                    "events_url": {"type": "string",
                                   "description": "Page listing workshops/events, if any"},
                    "instagram": {"type": "string", "description": "Handle without @"},
                    "still_open": {"type": "boolean"},
                },
                "required": ["website", "events_url", "instagram", "still_open"],
            },
        }
        out = self._search_loop(
            [{"role": "user", "content":
              f"Find the official website, the workshops/events page, and the Instagram handle "
              f"for the yoga studio \"{name}\" in {town}, {country}. Check whether it is still "
              f"open. Then call record_studio."}],
            [self.web_tool, tool], "record_studio", max_tokens=2048)
        return out or {}

    def web_sweep(self, region, today, start, end, queries):
        prompt = (
            f"Today is {today}. Find upcoming yoga-related special events (workshops, retreats, "
            f"teacher trainings, series, sound baths, kirtan, meditation events, community events) "
            f"between {start} and {end}, held within about {region['radius_miles']} miles of "
            f"{region.get('subtitle', region['name']).split('+')[0].strip()}, {region['country']}. Search the web with queries like:\n- "
            + "\n- ".join(queries)
            + "\nInclude events by independent teachers and at non-studio venues. Only include "
              "events with a specific date in the window and a real source link. "
              "Then call record_events once with everything you found."
        )
        out = self._search_loop([{"role": "user", "content": prompt}],
                                [self.web_tool, RECORD_TOOL], "record_events", max_tokens=8000)
        return (out or {}).get("events", [])
