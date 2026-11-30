# Tool reference — the contracts behind the catalog

> **Generated** by Oteny (`python -m hermeshost tools-catalog --format reference`) —
> do not edit by hand. The [tools-catalog](tools-catalog.md) tells you WHICH tools
> exist and how to request them; this reference is the **contract**: the exact
> parameters, the result shape, the error modes, and one worked example per tool —
> written so you (and your AI coding session) can author correct tool calls without
> ever reading platform source or a live box. The description under each tool is the
> SAME text your bot sees at runtime, so what you write in a skill and what the bot
> experiences never diverge.

**How to read an entry.** *Request via* is where the name goes in your
`agent-profile.yaml` (`tools.required` for a first-party tool, `toolset_contribution`
for a built-in toolset). *Parameters* is the JSON schema your bot's tool call must
satisfy. *Result* / *Errors* are what comes back. The example is a real call.

Your bot's **system-of-record seam** (e.g. an Odoo `/json/2/` uplink tool) is declared
by YOUR Talent, not listed here — see `restricted-talent-pattern.md` §3. For the
browser-driving discipline (selector maps, batching, fail-closed), read
[`browser-authoring.md`](browser-authoring.md) next to this file.

## The live web

### `web_search` — Web search

*first-party tool · request via `tools.required` · status **live** · cost A fraction of a cent*

> Search the web for current, real-world information and get a grounded answer with a Sources list. Use this for anything time-sensitive or factual you can't answer from memory (news, prices, schedules, 'latest X'). Prefer this over improvising a curl scrape — it is grounded and cited.

**Parameters**

```json
{
  "type": "object",
  "properties": {
    "query": {
      "type": "string",
      "description": "What to search for."
    }
  },
  "required": [
    "query"
  ]
}
```

**Result** — {text} — a grounded answer with a deduped 'Sources:' footer folded into the text ('…answer…\n\nSources:\n- <Title>: <url>'). Single key.

**Errors / edges** — {error:'query is required'} on an empty query. Plus the shared platform set: {error:'out_of_credits', message} → the owner tops up with /oteny_topup; {error:'tool temporarily unavailable'} → transient, retry once later; {error:'tool error (status N)'} → report, don't loop.

**Example**

```json
{
  "query": "ECB deposit rate today"
}
```

→

```json
{
  "text": "The ECB deposit facility rate is 2.00% \u2026\n\nSources:\n- ECB key interest rates: https://www.ecb.europa.eu/\u2026"
}
```

**Authoring notes** — Grounded + cited — prefer it over improvising a curl scrape for anything time-sensitive or factual. Flat price per query.

### `web_extract` — Read a web page

*first-party tool · request via `tools.required` · status **live** · cost A fraction of a cent*

> Extract clean text/markdown from one or more page URLs (no LLM summarization). Use when you already have a URL and need the page body. Prefer web_search for open questions. For clicking, forms, logins, or hard anti-bot pages use the browser_* tools instead.

**Parameters**

```json
{
  "type": "object",
  "properties": {
    "urls": {
      "type": "array",
      "items": {
        "type": "string"
      },
      "description": "List of URLs to extract (max 5).",
      "maxItems": 5
    },
    "char_limit": {
      "type": "integer",
      "description": "Per-page character budget (default 15000).",
      "minimum": 2000
    }
  },
  "required": [
    "urls"
  ]
}
```

**Result** — {results:[{url, title?, content, error?}, …]} — clean page text/markdown per URL (no LLM summary). Truncated with a head/tail ellipsis when over `char_limit` (default 15000). Partial results may accompany a top-level {error} when a later URL fails mid-batch.

**Errors / edges** — {error:'urls is required'} on empty/missing urls. Plus the shared platform set.

**Example**

```json
{
  "urls": [
    "https://www.ecb.europa.eu/stats/policy_and_exchange_rates/"
  ],
  "char_limit": 15000
}
```

→

```json
{
  "results": [
    {
      "url": "https://www.ecb.europa.eu/stats/policy_and_exchange_rates/",
      "title": "Monetary policy decisions",
      "content": "# Monetary policy decisions\n\nThe Governing Council \u2026"
    }
  ]
}
```

**Authoring notes** — Use when you already have a URL and need the page body. Prefer `web_search` for open questions. For clicking, forms, logins, or hard anti-bot pages use the browser_* tools. Bills a short browser linger window per call (reuse within the linger is free).

### `x_search` — X (Twitter) search

*first-party tool · request via `tools.required` · status **live** · cost A fraction of a cent*

> Search X (Twitter) for live posts and get a grounded answer with sources. A strong source for real-time and breaking news — general AND specialized — plus trending topics and what a specific @handle is posting. Pass the user's topic, question, or @handle as a non-empty `query`. Complements `web_search`: either works for news, so use whichever fits (or both). Use `web_search` instead for marketplace, shopping or auction LISTINGS and item prices (eBay, Marktplaats, …) — X can't browse those.

**Parameters**

```json
{
  "type": "object",
  "properties": {
    "query": {
      "type": "string",
      "description": "What to look up on X — a handle (e.g. @NousResearch), a topic, or a question."
    },
    "handles": {
      "type": "array",
      "items": {
        "type": "string"
      },
      "description": "Optional list of X handles (without @, max 10) to scope the search to specific accounts."
    },
    "from_date": {
      "type": "string",
      "description": "Optional start date filter in YYYY-MM-DD format."
    },
    "to_date": {
      "type": "string",
      "description": "Optional end date filter in YYYY-MM-DD format."
    }
  },
  "required": [
    "query"
  ]
}
```

**Result** — {text} — a grounded answer with url citations folded in as a 'Sources:' footer. Single key.

**Errors / edges** — Empty query → {error:'query is required', message} (use an @handle or topic; do NOT retry empty; non-X web/news/marketplace searches go to web_search). Plus the shared platform set.

**Example**

```json
{
  "query": "what is @NousResearch posting this week"
}
```

→

```json
{
  "text": "NousResearch announced \u2026\n\nSources:\n- https://x.com/NousResearch/status/\u2026"
}
```

**Authoring notes** — Only `query` is honored — put handles, date hints, and operators IN the query text (extra args are ignored). Strong for real-time/breaking news and what a specific @handle posts; flat price per call.

### `youtube_transcript` — YouTube transcripts

*first-party tool · request via `tools.required` · status **live** · cost A fraction of a cent*

> Fetch the transcript of a specific YouTube video (and optionally summarize or answer a question about it). Use whenever the user shares a YouTube link or asks you to watch / summarize / monitor a video or channel — a web search can't read the video's audio. Pass the video URL or id as `url`.

**Parameters**

```json
{
  "type": "object",
  "properties": {
    "url": {
      "type": "string",
      "description": "A YouTube video URL or video id."
    },
    "prompt": {
      "type": "string",
      "description": "Optional focus, e.g. 'summarize the key points' or a question."
    }
  },
  "required": [
    "url"
  ]
}
```

**Result** — {transcript, title?} — the FULL raw transcript.

**Errors / edges** — {error:'no transcript found for that video'} · a provider error or empty scrape returns {error:'youtube_transcript_unavailable', message} at zero charge and points to video_analyze. Plus the shared platform set.

**Example**

```json
{
  "url": "https://www.youtube.com/watch?v=abc123",
  "prompt": "key points"
}
```

→

```json
{
  "transcript": "welcome back everyone, today we're looking at \u2026",
  "title": "Q2 earnings breakdown"
}
```

**Authoring notes** — `prompt` is NOT applied server-side — you always get the raw transcript back; summarize/answer yourself after it returns. A bare video id works as `url`. Flat price per video.

### `travel` — Travel, transport & places

*first-party tool · request via `tools.required` · status **live** · cost A fraction of a cent*

> Travel, transport & places — real door-to-door routing from Google Maps (real stops, lines & times) with a tappable Google Maps link on every answer. Handles: driving distance + time; public transport & trains (`transit` — routes, transfers, the next departure); `departures` (the next transit departure on a route); place lookup (name → address, rating, open-now); resolving a pasted Google Maps link to an exact spot (`resolve_url`); flights / multi-step itineraries / journeys (`plan`). Structured `action`s — `place_lookup`, `distance`, `transit`, `departures` — take plain place NAMES as `origin`/`destination` (or `query` for a single place); flights (options, times, status & delays) and multi-step itinerary / journey planning (`action: plan` — put the full natural-language question in `query`). No place-ids needed. **When the user pastes a Google Maps link (`maps.app.goo.gl/…`, `maps.google.com/…`, a 'share my location'/dropped-pin link) — e.g. 'I'm here, how do I get home' — call `action: resolve_url` with the link in `url` FIRST to get the EXACT coordinates, then use the returned `latlng` as `origin`. NEVER guess the place from the link's text/slug — that lands kilometres off.** Use this (not `web_search`) for anything about getting somewhere. Don't re-resolve a place or re-request a route you already looked up this conversation — reuse the earlier result (results are cached, so a re-ask wastes a turn). Set `static_map: true` to ALSO return an in-chat image of the route (a real Google map) when the user wants to SEE one — the tappable map link is always included regardless.

**Parameters**

```json
{
  "type": "object",
  "properties": {
    "action": {
      "type": "string",
      "enum": [
        "place_lookup",
        "distance",
        "transit",
        "departures",
        "resolve_url",
        "plan"
      ],
      "description": "Travel operation: `place_lookup`, `distance`, `transit`, `departures` (next transit departure on a route), `resolve_url` (turn a pasted Google Maps link into exact coordinates — pass the link in `url`), or `plan` for flights / itineraries / journeys / any free-form travel question (put it in `query`)."
    },
    "url": {
      "type": "string",
      "description": "For `resolve_url`: the Google Maps link the user pasted (maps.app.goo.gl/…, maps.google.com/…, a shared-location pin). Resolved server-side to exact coordinates + a named address."
    },
    "query": {
      "type": "string",
      "description": "A single place name (place_lookup), OR the full natural-language travel question for `plan` (e.g. 'flights Amsterdam→JFK next Tuesday with current delays', 'plan a 3-day Rome itinerary')."
    },
    "origin": {
      "type": "string",
      "description": "Origin place name (distance/transit)."
    },
    "destination": {
      "type": "string",
      "description": "Destination place name (distance/transit)."
    },
    "static_map": {
      "type": "boolean",
      "description": "Set true to ALSO return an in-chat image of the route (a real Google Static Map). Use only when the user wants to SEE a map; the tappable Google Maps deeplink is always included anyway."
    }
  },
  "required": [
    "action"
  ]
}
```

**Result** — `text` is always present; route/place actions add {deeplink, source, as_of} (transit also nl_overlay); resolve_url adds {lat, lng, latlng, address, place_id}; plan adds {grounded, n_sources}. With static_map:true the result also carries media:'MEDIA:<path>' — a route map image; relay that token in your reply to deliver it.

**Errors / edges** — {error:'origin and destination are required'} · {error:'a place name is required'} · resolve_url without a Google Maps link → {error, fallback_hint}. A provider failure never raises: you get {text:"I couldn't reach …", deeplink, error, fallback_hint} — obey the fallback_hint (share the deeplink; do NOT retry with variations). Plus the shared platform set.

**Example**

```json
{
  "action": "transit",
  "origin": "Rotterdam Centraal",
  "destination": "Duisburg Hbf"
}
```

→

```json
{
  "text": "Leave 14:25: ICE 123 direct, arrives 16:12 \u2026",
  "deeplink": "https://www.google.com/maps/dir/\u2026",
  "source": "google_routes",
  "as_of": "2026-07-12T09:00Z"
}
```

**Authoring notes** — One tool, six actions (place_lookup · distance · transit · departures · resolve_url · plan). ALWAYS relay the deeplink — every answer carries a tappable map link. Repeat lookups within minutes are cached (free).

### `flight_status` — Flight status & gate

*first-party tool · request via `tools.required` · status **live** · cost A fraction of a cent*

> Live flight STATUS by flight number — real scheduled vs actual times (delay), status (expected/boarding/departed/arrived/cancelled), terminal, gate, and route. Structured data from an aviation feed, NOT a web guess. **Use this — never `web_search` or `travel plan` — for a flight's status/gate/delay/cancellation** (those invent gates and numbers). Pass the flight number in `flight` (e.g. 'KL1001', 'BA430'). If a flight isn't found or the feed is down, it says so and gives a Google Flights link — never guess a gate/status.

**Parameters**

```json
{
  "type": "object",
  "properties": {
    "flight": {
      "type": "string",
      "description": "The flight number (IATA or ICAO, with or without a space), e.g. 'KL1001', 'BA 430', 'AF1640'."
    }
  },
  "required": [
    "flight"
  ]
}
```

**Result** — Found: {flight, status, cancelled, dep_airport, arr_airport, dep_scheduled, dep_estimated, arr_scheduled, arr_estimated, dep_terminal, dep_gate, arr_terminal, arr_gate, delay_min, distance_km, text, deeplink, found:true} — `text` is ready to relay. Not found: {text, deeplink, found:false, fallback_hint}.

**Errors / edges** — {error:'a flight number is required (e.g. KL1001)', fallback_hint} · a provider failure → {text:"I couldn't reach live flight status…", deeplink, error, fallback_hint} — share the deeplink, don't retry variations. Plus the shared platform set.

**Example**

```json
{
  "flight": "KL1001"
}
```

→

```json
{
  "flight": "KL1001",
  "status": "departed",
  "delay_min": 12,
  "dep_airport": "AMS",
  "arr_airport": "LHR",
  "text": "KL1001 departed AMS 09:12 (+12 min), arriving LHR ~09:35 \u2026",
  "deeplink": "https://www.google.com/travel/flights?q=KL1001",
  "found": true
}
```

**Authoring notes** — Structured live data from an aviation feed, not a web guess. Results are briefly cached; a not-found lookup is not charged.

## Read & understand what you send

### `parse_document` — Read images & documents

*first-party tool · request via `tools.required` · status **live** · cost A fraction of a cent*

> Understand an IMAGE or a PDF: extract/transcribe text, read tables, describe a photo or screenshot, or answer a question about a document. Pass a local file path, an http(s) URL, or a data: URL as `source`, and an optional `prompt` to focus the read (e.g. 'just the totals table', 'what does this error say?'). Handles multi-page PDFs and images uniformly.

**Parameters**

```json
{
  "type": "object",
  "properties": {
    "source": {
      "type": "string",
      "description": "Local path, http(s) URL, or data: URL of the image/PDF."
    },
    "prompt": {
      "type": "string",
      "description": "Optional focus for the extraction/answer."
    }
  },
  "required": [
    "source"
  ]
}
```

**Result** — {text} — the extraction/answer, single key. Without a `prompt` it extracts/transcribes and summarizes, preserving tables as markdown.

**Errors / edges** — {error:'source is required'} · {error:'source is not valid base64'} · a size cap: {error:'document exceeds N MB limit'} → pass an http(s) link instead of a local file. Plus the shared platform set.

**Example**

```json
{
  "source": "/home/user/invoice.pdf",
  "prompt": "just the totals table"
}
```

→

```json
{
  "text": "| Item | Total |\n| Hosting | \u20ac12.50 |\n\u2026"
}
```

**Authoring notes** — IMAGE or PDF; `source` takes a local path, an http(s) URL, or a data: URL (local files are encoded for you). Metered by document size — cost scales with pages.

### `vision_analyze` — See an image

*first-party tool · request via `tools.required` · status **live** · cost A fraction of a cent*

> Read a file or URL image or document. Accepts an http(s) URL or a local file path. Do not call this for an image the user already sent inline. That image is already visible. Use this for files or URLs, not inline chat images. Works on any model — a dedicated perception engine returns text.

**Parameters**

```json
{
  "type": "object",
  "properties": {
    "image_url": {
      "type": "string",
      "description": "http(s) URL or local file path. Not an inline chat image."
    },
    "question": {
      "type": "string",
      "description": "Optional question about the image/document."
    }
  },
  "required": [
    "image_url"
  ]
}
```

**Result** — {text} — what the image/document shows, or the answer to `question`. Same engine and contract as parse_document (image_url→source, question→prompt).

**Errors / edges** — Identical to parse_document: source required / not valid base64 / the MB size cap. Plus the shared platform set.

**Example**

```json
{
  "image_url": "https://example.com/screenshot.png",
  "question": "what does this error say?"
}
```

→

```json
{
  "text": "The dialog reports 'disk full \u2014 free 2 GB and retry'."
}
```

**Authoring notes** — Call whenever the user references an image, screenshot, or PDF — the image is understood by a dedicated perception engine and the result comes back as text, on any model.

### `video_analyze` — Understand a video

*first-party tool · request via `tools.required` · status **live** · cost Billed by length — confirms first*

> Watch and understand a VIDEO: describe what happens, the actions and their timestamps, and answer a question about it. Use this for video files or links (for a still image or PDF use parse_document instead). Pass the video's local path, an http(s) link, or a YouTube link as `video_url`, and what you want to know as `question`. Optional: `detail`='detailed' for fine cues (costs more), `fps` below 1 (e.g. 0.25) for long/slow footage to save cost, `clip` to look at only part of a long video. This is a paid tool billed by video length — for a long clip, confirm with the user first. It DESCRIBES observable behaviour with evidence; it does not diagnose.

**Parameters**

```json
{
  "type": "object",
  "properties": {
    "video_url": {
      "type": "string",
      "description": "Local path, http(s) URL, file:// URL, or YouTube URL of the video."
    },
    "question": {
      "type": "string",
      "description": "What you want to know about the video."
    },
    "detail": {
      "type": "string",
      "enum": [
        "overview",
        "detailed"
      ],
      "description": "overview = cheaper low-res (default); detailed = high-res for fine cues (costs more)."
    },
    "fps": {
      "type": "number",
      "description": "Frames sampled per second (default 1). Use below 1 (e.g. 0.25) for long, mostly-static footage to save cost."
    },
    "clip": {
      "type": "object",
      "properties": {
        "start": {
          "type": "number"
        },
        "end": {
          "type": "number"
        }
      },
      "description": "Optional second offsets to analyse only part of a long video."
    }
  },
  "required": [
    "video_url",
    "question"
  ]
}
```

**Result** — {text} — what happens in the video, actions with timestamps, or the answer to `question`.

**Errors / edges** — {error:'video_url is required'} · a size cap: {error:'video exceeds N MB limit; share an http(s) link for a longer/larger video'} · a processing failure surfaces as {error:'tool call failed'}. Plus the shared platform set.

**Example**

```json
{
  "video_url": "https://youtu.be/abc123",
  "question": "what product is demonstrated and when?",
  "detail": "overview"
}
```

→

```json
{
  "text": "0:00\u20130:40 unboxing; 0:40\u20132:10 the vendor demonstrates \u2026"
}
```

**Authoring notes** — Billed by video length — confirm with the user before long clips. Cost levers: detail:'overview' (default), fps below 1 (e.g. 0.25) for mostly-static footage, clip:{start,end} to analyse only a segment. One long call — it can take minutes.

### `transcribe_audio` — Understand a voice note

*first-party tool · request via `tools.required` · status **live** · cost A fraction of a cent*

> Transcribe a voice note or audio file to text (speech→text) in whatever language(s) were spoken. A VOICE NOTE is already transcribed for you before your turn starts: the quoted line at the top of the user message is that machine transcript, and names in it may be misheard. Call this tool for an audio FILE the user sent, or to re-transcribe a cached voice note with `context` (the names, places and terms you expect) when the transcript looks garbled. Pass the audio as `source` (a local file path, an http(s) URL, or a data: URL). Returns {text, language, engine}. Do NOT use this to SPEAK text — that is `text_to_speech`.

**Parameters**

```json
{
  "type": "object",
  "properties": {
    "source": {
      "type": "string",
      "description": "Audio file: local path, http(s) URL, or data: URL (e.g. a voice note)."
    },
    "context": {
      "type": "string",
      "description": "Names, places and terms likely to occur, comma-separated (e.g. 'Fabien Pinckaers, Odoo, Oteny'). The engine prefers these spellings."
    },
    "languages": {
      "type": "string",
      "description": "Language(s) likely to occur, ISO-639-1, comma-separated (e.g. 'nl,en'). A hint only — recognition is automatic and never forced."
    }
  },
  "required": [
    "source"
  ]
}
```

**Result** — {text, language?, languages?, engine} — the verbatim transcript in the spoken language(s); `language` is the detected primary language, `languages` appears when the clip switches languages, `engine` names the engine that answered (`gemini` first, `xai` as the fallback). Text-only (no file is produced).

**Errors / edges** — {error:'source is required'} · {error:'source is not valid base64 audio'} · a size cap: {error:'audio exceeds N MB limit', bytes}. Plus the shared platform set.

**Example**

```json
{
  "source": "/home/user/voice-note.ogg",
  "context": "Fabien Pinckaers, Odoo, Oteny",
  "languages": "nl,en"
}
```

→

```json
{
  "text": "Noteer Fabien als een lead. Fabien is CEO van Odoo.",
  "language": "nl",
  "engine": "gemini"
}
```

**Authoring notes** — Speech→text (a voice note, a recording). A Telegram voice note is already transcribed by the gateway through this same engine before the turn starts. `context` (names/terms) fixes spellings; `languages` is a hint, never forced. To SPEAK text use text_to_speech. Priced per minute of audio.

## Create media

### `image_generate` — Generate, enhance & combine images

*first-party tool · request via `tools.required` · status **live** · cost A fraction of a cent*

> Generate, ENHANCE, EDIT, or COMBINE images and deliver the result as a native photo. Best for ACCURATE PROMPT-FOLLOWING or READABLE TEXT — posters, infographics, diagrams, signs, UI mockups, logos with words — and for enhancing/refining a photo the user shared (pass `source` or `sources`) or combining up to 14 photos into one output (pass `sources` with every input path). Backed by Gemini Nano Banana. DEFAULT to `quality:"standard"` (fast, cheap — a few cents). Escalate to `quality:"high"` (Nano Banana Pro) only for complex text/typography, precise multi-image combines, or careful edits, and 2K/4K only when needed — those cost noticeably more, so tell the user the higher cost and get a yes first. For a photorealistic or artistic picture with no important text and NO input image, prefer `imagine_image`. Do NOT use this to ANALYZE an image — that is `vision_analyze`. Never shell out to an image CLI; this is the metered, delivered image path.

**Parameters**

```json
{
  "type": "object",
  "properties": {
    "prompt": {
      "type": "string",
      "description": "What to draw, how to enhance/edit, or how to combine the inputs. Be specific: subject, style, composition, colors, mood, and any exact text to render."
    },
    "quality": {
      "type": "string",
      "enum": [
        "standard",
        "high"
      ],
      "description": "standard = fast/cheap (default). high = Nano Banana Pro for text-heavy images, precise edits, or multi-image combines; costs more — confirm with the user first."
    },
    "image_size": {
      "type": "string",
      "enum": [
        "1K",
        "2K",
        "4K"
      ],
      "description": "Output resolution. 1K (default) suits chat/social; 2K/4K cost more — confirm first."
    },
    "aspect_ratio": {
      "type": "string",
      "description": "e.g. '1:1', '16:9', '9:16', '4:3', '3:4'. Default '1:1'."
    },
    "sources": {
      "type": "array",
      "items": {
        "type": "string"
      },
      "description": "Input images to enhance, edit, or combine (1–14). Each entry is a local path, http(s) URL, or data: URL. Prefer this when the user shared multiple photos. Wins over `source` when non-empty."
    },
    "source": {
      "type": "string",
      "description": "Optional single input image to enhance/edit (local path, http(s) URL, or data: URL). Prefer `sources` when combining multiple images."
    }
  },
  "required": [
    "prompt"
  ]
}
```

**Result** — {success: true, image: '<abs path>', text: '<caption>'} — the photo is delivered to the user AUTOMATICALLY; never paste the path into your reply.

**Errors / edges** — {error:'image_blocked', reason, message} → rephrase; do NOT retry the identical prompt. {error:'prompt is required'}. Input images: {error:'source is not valid base64'} · {error:'input image exceeds N MB limit'} · {error:'at most 14 source images allowed'}. Plus the shared platform set.

**Example**

```json
{
  "prompt": "Enhance this photo: sharpen detail, fix lighting and white balance, reduce noise, keep the subject and composition unchanged. Natural look, no filters or style transfer.",
  "sources": [
    "/home/user/.hermes/media/photo.jpg"
  ],
  "quality": "standard",
  "image_size": "1K"
}
```

→

```json
{
  "success": true,
  "image": "/home/user/.hermes/media/img_0012.png",
  "text": "Here's the enhanced photo."
}
```

**Authoring notes** — Best for ACCURATE PROMPT-FOLLOWING and READABLE TEXT (posters, diagrams, logos), ENHANCING a shared photo (pass `source` or `sources`), and COMBINING up to 14 photos (pass `sources`). quality:'high' costs more — confirm first. Fast photoreal/stylized with no input image → imagine_image. Combine example: {"prompt":"Combine these images into one natural photo: place the person from image 1 into the scene from image 2. Match lighting and perspective; keep faces and clothing faithful; no text overlays.","sources":["/path/person.jpg","/path/beach.jpg"],"quality":"high","aspect_ratio":"4:3"}.

### `imagine_image` — Photoreal & artistic images

*first-party tool · request via `tools.required` · status **live** · cost A fraction of a cent*

> Generate a PHOTOREALISTIC or ARTISTIC/stylized image FAST and deliver it to the user. Best for lifelike photos, creative illustration, scenes, characters, product/lifestyle shots, and 'imagine this' visuals where vivid realism or style matters more than embedded text. Backed by xAI Grok Imagine. Use `image_generate` instead when the image must contain accurate TEXT/labels/diagrams or you need to EDIT an existing image. Never shell out to an image CLI; this is a metered, delivered image path.

**Parameters**

```json
{
  "type": "object",
  "properties": {
    "prompt": {
      "type": "string",
      "description": "What to imagine. Describe the subject, style, lighting, mood, and composition."
    },
    "resolution": {
      "type": "string",
      "enum": [
        "1k",
        "2k"
      ],
      "description": "Output resolution. 1k (default) suits chat; 2k costs a little more."
    },
    "aspect_ratio": {
      "type": "string",
      "description": "e.g. '1:1', '16:9', '9:16', '4:3'. Default '1:1'."
    }
  },
  "required": [
    "prompt"
  ]
}
```

**Result** — {success: true, media: 'MEDIA:<abs path>', text: '<caption>'} — NOT auto-delivered: you MUST relay the MEDIA:<path> token in your reply for the image to reach the user.

**Errors / edges** — {error:'image_failed', message} → rephrase; do NOT retry the identical prompt. {error:'prompt is required'}. Plus the shared platform set.

**Example**

```json
{
  "prompt": "golden-hour photo of a Dutch fishing village, cinematic, 35mm",
  "resolution": "1k",
  "aspect_ratio": "16:9"
}
```

→

```json
{
  "success": true,
  "media": "MEDIA:/home/user/.hermes/media/img_0034.jpg",
  "text": "A warm golden-hour harbor scene."
}
```

**Authoring notes** — FAST photorealistic/artistic generation. Needs readable embedded text or an edit of an existing image → image_generate instead. Flat price per image by resolution.

### `text_to_speech` — Spoken replies (voice)

*first-party tool · request via `tools.required` · status **live** · cost A fraction of a cent*

> Speak text aloud and deliver it to the user as a voice/audio note (text→speech). Use when the user asks you to 'say', 'read aloud', 'send a voice note', or narrate something, or wants audio instead of text. Pass the `text` to speak and optionally a `voice` (eve, ara, rex, sal, leo). Keep it reasonably short; it is billed per character. Do NOT use this to TRANSCRIBE audio — that is `transcribe_audio`.

**Parameters**

```json
{
  "type": "object",
  "properties": {
    "text": {
      "type": "string",
      "description": "The text to speak aloud."
    },
    "voice": {
      "type": "string",
      "enum": [
        "eve",
        "ara",
        "rex",
        "sal",
        "leo"
      ],
      "description": "Voice to use (default eve)."
    },
    "language": {
      "type": "string",
      "description": "Language code, e.g. 'en' (default)."
    }
  },
  "required": [
    "text"
  ]
}
```

**Result** — {success: true, media: 'MEDIA:<abs path>', text: "Here's the audio."} — delivered to the user automatically as a voice/audio note (ogg/opus arrives as a voice bubble).

**Errors / edges** — A length cap: {error:'text exceeds N characters — shorten it or split into multiple calls.', chars} · {error:'tts_failed', message: 'No audio returned.'} · {error:'text is required'}. Plus the shared platform set.

**Example**

```json
{
  "text": "Goedemorgen! Je afspraak is om tien uur.",
  "voice": "eve",
  "language": "nl"
}
```

→

```json
{
  "success": true,
  "media": "MEDIA:/home/user/.hermes/media/tts_0007.ogg",
  "text": "Here's the audio."
}
```

**Authoring notes** — Billed per character — keep it short; narrate at length only when asked. The reverse (speech→text) is transcribe_audio.

### `video_generate` — Short AI videos

*first-party tool · request via `tools.required` · status **live** · cost Billed by length — confirms first*

> Generate a SHORT AI VIDEO CLIP from a text prompt (or animate an `image`) and deliver it to the user. Use when the user asks you to make/generate a video, animation, or short clip. Clips are a few seconds (default 5s, max 10s) at 480p (default) or 720p. Video is the MOST EXPENSIVE tool — it costs per second and a clip is many times the price of an image — so confirm with the user before generating, keep clips short, and use 480p unless they ask for 720p. Generation takes up to a few minutes.

**Parameters**

```json
{
  "type": "object",
  "properties": {
    "prompt": {
      "type": "string",
      "description": "What the video should show (motion, subject, scene). Required unless `image` is given."
    },
    "image": {
      "type": "string",
      "description": "Optional input image to animate (local path, http(s) URL, or data: URL) — image→video."
    },
    "duration": {
      "type": "integer",
      "description": "Clip length in seconds (default 5, max 10)."
    },
    "resolution": {
      "type": "string",
      "enum": [
        "480p",
        "720p"
      ],
      "description": "480p (default, cheaper) or 720p (costs more)."
    },
    "aspect_ratio": {
      "type": "string",
      "description": "e.g. '16:9' (default), '9:16', '1:1'."
    }
  },
  "required": [
    "prompt"
  ]
}
```

**Result** — {success: true, media: 'MEDIA:<abs path>.mp4', text: "Here's the video."} — relay the MEDIA: token in your reply to deliver the clip.

**Errors / edges** — {error:'video_failed', reason?, message} → rephrase; do NOT immediately retry the identical request. {error:'video_timeout', message, request_id} → try a shorter clip or 480p. {error:'prompt is required'} (unless `image` is given). A failure/timeout is NOT charged. Plus the shared platform set.

**Example**

```json
{
  "prompt": "a paper boat drifting down a rain-soaked street, cinematic",
  "duration": 5,
  "resolution": "480p"
}
```

→

```json
{
  "success": true,
  "media": "MEDIA:/home/user/.hermes/media/vid_0002.mp4",
  "text": "Here's the video."
}
```

**Authoring notes** — The PRICIEST tool — billed per second × resolution; CONFIRM with the user before generating. Pass `image` to animate a still (image→video). One long call, up to a few minutes; clips max 10 s.

## Browse real websites

### `browser` — Browse real websites

*built-in toolset · request via `toolset_contribution` · status **live** · cost A fraction of a cent*

**Result** — Each native tool returns JSON with `success` plus its payload. Aim results echo `generation` and `tree`. Same hash: tiny. Hash changed: that result already has the tree (`this-snapshot`). Elements are `[ref=eN]` with roles and visible labels.

**Errors / edges** — A blocked/errored navigation, a timeout, or an 'unstable session' notice means the page is not usable — fail closed per your skill's rules rather than retrying past a second identical error.

**Authoring notes** — The toolset's per-tool surface:

- `browser_navigate(url)` — Open a page. The result already carries a compact tree — that is the first look.
- `browser_snapshot(full?)` — Call only when the last aim result has no tree, or you asked for `full=true`. Elements carry `[ref=eN]` with roles + visible labels — **never CSS ids/classes**.
- `browser_click(ref)` — Click a same-generation `@eN` or a named selector (no `@` prefix). Result echoes `generation` and `tree`.
- `browser_type(ref, text)` — Type into the named selector the tree prints (role=textbox[name="…"]). A same-generation `@eN` is optional glue and must pair-check. A number alone is refused. Result echoes `generation` and `tree`. `value_matched` is not in the model JSON.
- `browser_press(key)` — Press a key ('Enter', 'Tab', 'Escape', 'ArrowDown'). Peeks under the same generation/tree rule as click.
- `browser_scroll(direction)` — Scroll 'up' or 'down'. Peeks once at the end. Same hash: tiny. Hash changed: that result already has the tree.
- `browser_back()` — Browser history back. Peeks under the same generation/tree rule as click.
- `browser_get_images()` — List the images on the page. No peek.
- `browser_vision(question, annotate?)` — Ask a vision model about a screenshot — the SLOWEST browser tool; reserve it for what the DOM genuinely can't tell you. No peek.
- `browser_console(clear?, expression?)` — Read console messages / evaluate a JS expression. Peeks only when `expression` runs page JS. The safety policy BLOCKS reading form values, cookies, storage, and network primitives from JS — verify form state from the attached tree, never via JS.

Your bot also carries the delivered `oteny-web-operator` skill (visible on the box) with the operating discipline; the authoring-side counterpart is `browser-authoring.md` in this directory.

### `browser_request_human` — Hand the browser to you

*first-party tool · request via `tools.required` · status **live** · cost Included*

> Hand the live browser to a human for a step only a person can do — a real login, two-factor/2FA code, or a captcha the cloud browser could not auto-solve. The same session survives a restart of this process while its clocks hold, so a login done earlier is still there: hand off only on a real login or 2FA wall you see on the page. Sends a secure live-view link into THIS chat (whoever asked) and pauses; you then resume on the SAME browser session once someone replies. That link lets whoever holds it complete the sign-in — in a group, anyone there can act on it, not only the owner. Use this ONLY after trying yourself: captchas are auto-solved by the cloud browser, so retry first and reserve handoff for genuine logins/2FA. Logins PERSIST across turns and days (a per-tenant browser profile plus the session is reused between your messages), so before asking for a handoff, navigate to the site and check whether you are ALREADY signed in from an earlier session — only hand off if you actually hit a login or 2FA wall. Bandwidth note: the cloud browser bills by proxy GB (the dominant cost), so for text/DOM-only work block images/media/fonts via browser_cdp (request interception). Prefer web_search/web_extract or curl for plain fetches — the browser is for interaction, not retrieval. If the user wants you to remember this login for next time, offer `connect_login` (a secure link to save it) instead of a fresh handoff each visit.

**Parameters**

```json
{
  "type": "object",
  "properties": {
    "reason": {
      "type": "string",
      "description": "Short reason for the handoff, shown to the owner (e.g. 'to log in to your bank', 'to enter the 2FA code')."
    }
  },
  "required": []
}
```

**Result** — {status:'sent', message} — the owner received a secure live-view link; end your turn and continue when they reply 'done' (the SAME browser session resumes, logged in).

**Errors / edges** — {status:'no_session'} → open the site with browser_navigate first. {status:'no_channel', message with the link} → the owner could not be messaged; relay the link in your reply.

**Example**

```json
{
  "reason": "to enter the 2FA code"
}
```

→

```json
{
  "status": "sent",
  "message": "I've sent you a secure live-view link\u2026 reply 'done' and I'll continue on the same page."
}
```

**Authoring notes** — Hand off ONCE per login wall, then wait — never loop sign-in. Logins persist across sessions and days; check whether you are already signed in before asking. For a recurring login, steer the owner to connect_login instead (stored securely, auto-signs-in every visit). Delivers to the chat the call came from, not always the owner's private DM — that link is writable, so whoever holds it can complete the sign-in.

### `browser_watch` — Watch the browser live

*first-party tool · request via `tools.required` · status **live** · cost Included*

> Send a READ-ONLY live view of the browser session you have open right now, and again after a restart of this process when the chat's link is gone: the recording did not die with the process, and browser_list_sessions names the session to remint it from. into THIS chat, so whoever is talking to you can watch the page while you work. Nobody can type or click through this link — it is watch-only (for a real takeover, e.g. a login/2FA wall, use browser_request_human instead). Call it once, right after you open the page and BEFORE you start filling or clicking, so the owner is watching from the start. Do not call it again for the same still-open session — the link stays live for as long as the session does.

**Result** — {status:'sent', message} — a read-only live-view link went to the chat this call came from. Nobody can type through it.

**Errors / edges** — {status:'no_session'} → call browser_navigate first. {status:'no_channel', message with the link} → could not message the chat; relay the link in your reply.

**Example**

```json
{}
```

→

```json
{
  "status": "sent",
  "message": "I've sent a live, read-only view of this session in Telegram."
}
```

**Authoring notes** — Call it once, right after you open the page and BEFORE you start filling or clicking — so the owner is watching from the start, not joining mid-way. Do not call it again for the same still-open session. This is watch-only: for a real takeover (a login/2FA wall), use browser_request_human instead.

### `browser_replay` — Replay a past run

*first-party tool · request via `tools.required` · status **live** · cost Included*

> Send a link to WATCH BACK a browser session that already finished — a recording, read-only, available up to 48 hours after it closed. A restart of this process does not end a session or its recording; remint a lost link from browser_list_sessions. Use this when someone asks to see a run that already ended ('show me what you did', 'can I see that filing'). For a session still open right now, use browser_watch instead. Without session_id, replays the most recently closed session — call browser_list_sessions first if you need to name an older one.

**Parameters**

```json
{
  "type": "object",
  "properties": {
    "session_id": {
      "type": "string",
      "description": "Which closed session to replay. Omit for the most recently closed one. Get older ids from browser_list_sessions."
    }
  },
  "required": []
}
```

**Result** — {status:'sent', message} — a read-only recording link of a closed session went to the chat this call came from.

**Errors / edges** — {status:'expired'} → past the 48-hour replay window. {status:'busy'} → not ready yet, try again shortly. {status:'no_session'} → nothing recent to replay. {status:'no_channel', message with the link} → could not message the chat; relay the link in your reply.

**Example**

```json
{}
```

→

```json
{
  "status": "sent",
  "message": "I've sent the recording of that session in Telegram."
}
```

**Authoring notes** — Omit session_id for the most recently closed session. Use browser_list_sessions first when the owner names an older run, or when you are not sure the most recent one is the right one.

### `browser_list_sessions` — List recent browser sessions

*first-party tool · request via `tools.required` · status **live** · cost Included*

> List this bot's own recent browser sessions — open ones browser_watch can show live, and closed ones (within 48 hours) browser_replay can show by session_id. Returns id, status (open/closed), and when each opened/closed. The list survives a restart of this process: when a chat's Watch or Replay link is gone, find the session here and remint it. Never a URL — call browser_watch or browser_replay for that.

**Result** — {sessions: [{id, status, created_at, closed_at}, …]} — this bot's own recent sessions, newest first. Never a URL.

**Errors / edges** — {status:'error', message} on a platform problem.

**Example**

```json
{}
```

→

```json
{
  "sessions": [
    {
      "id": "sess_123",
      "status": "open",
      "created_at": 1758000000,
      "closed_at": null
    },
    {
      "id": "sess_120",
      "status": "closed",
      "created_at": 1757990000,
      "closed_at": 1757990600
    }
  ]
}
```

**Authoring notes** — A helper for picking a session_id, not a capability on its own — call browser_watch on an open id or browser_replay on a closed one.

### `browser_download` — Download a file off a site

*first-party tool · request via `tools.required` · status **live** · cost A fraction of a cent*

> Save a file the cloud browser just downloaded (a database dump, PDF, CSV, spreadsheet, image, or zip) and get a public share link. The browser is REMOTE, so the file is NOT on this machine — you can't find it in a folder, `ls ~/Downloads`, or `curl` it. This retrieves it from the browser and returns an Oteny Drop link (big files stream straight to storage and expire in a few days). Call it right after the download finishes. Omit `path` to list/auto-pick the downloaded file; pass `path` to choose when several were downloaded. For a plain web page or an API response, use `curl` instead — this is only for files the browser itself downloaded.

**Parameters**

```json
{
  "type": "object",
  "properties": {
    "path": {
      "type": "string",
      "description": "Which downloaded file to save, when several exist (the filename from the listing). Omit to auto-pick a single download or list them."
    }
  },
  "required": []
}
```

**Result** — {ok: true, url, name, size, expires_at?} — the file the REMOTE cloud browser downloaded, republished as a share link. With several downloads: {ok, files: [{path, size}], message} → call again with `path`.

**Errors / edges** — {ok:false, files:[], message} → the download hasn't finished; retry. {status:'capped'} → the owner must top up. A large file returns {ok:false, status:'transferring', message} → poll by calling again in ~20s; do NOT re-trigger the download.

**Example**

```json
{
  "path": "export.csv"
}
```

→

```json
{
  "ok": true,
  "url": "https://drop.example/abc/export.csv"
}
```

**Authoring notes** — The browser is REMOTE: a downloaded file is NOT on the bot's machine — never look in ~/Downloads or curl the portal. Trigger the download in the browser, then call this.

### `browser_needs_login` — Signal a login is required

*first-party tool · request via `tools.required` · status **live** · cost Included*

> Report that the page has hit a sign-in or two-factor/2FA wall that only the account owner can pass, so this turn cannot proceed. Call this once you reach a login or verification step you cannot complete yourself (the cloud browser could not auto-solve it and no saved login carried you through). Unlike a live handoff, this does NOT open a live view or message anyone and does NOT keep the browser open — it simply reports that a human login is required so you can END THE TURN cleanly. Do not retry the login, do not enter credentials, and do not wait: report and stop. Check FIRST whether you are already signed in from a saved login before calling this — logins persist across turns, so most visits need no login at all.

**Result** — {status:'login_required', message} — a human sign-in / 2FA wall only the owner can pass was hit. END your turn now; do not retry, do not enter credentials, do not wait. The owner logs in later from a button and the workflow re-runs you once the session is authenticated.

**Errors / edges** — None — this is a terminal signal for the turn, not an action that fails.

**Example**

```json
{}
```

→

```json
{
  "status": "login_required",
  "message": "A human login or 2FA step is required to continue. End the turn now."
}
```

**Authoring notes** — The isolated-run twin of browser_request_human: it opens NO live view and messages no one — a fresh, owner-driven login session is minted out of band. Check whether a saved login already carried you through before calling it, and call it at most ONCE per wall, then stop — never re-drive sign-in or re-request a code.

### `browser_list_profile` — Check saved browser sign-in

*first-party tool · request via `tools.required` · status **live** · cost Included*

> Check whether this bot already has a saved browser sign-in (cookie jar). Returns exists true or false. Never prints a profile id. Website passwords are a different store — use list_logins for those. If the site asks you to log in again after two failures, wait five minutes, then ten, then ask the owner. Do not retry a busy (409) error as a blip.

**Result** — {exists: true|false} — whether this bot already has a saved browser cookie snapshot. Never includes a profile id.

**Errors / edges** — A platform error returns {status:'error', message}. A busy window returns a cannot-retry notice — wait, then ask the owner. Do not treat that as a blip.

**Example**

```json
{}
```

→

```json
{
  "exists": true
}
```

**Authoring notes** — This is the cookie snapshot, not website passwords. Use list_logins for the password store. If the site still asks you to log in after two failures, wait five minutes, then ten, then ask the owner.

### `browser_recall` — Recall pages the browser saw before

*first-party tool · request via `tools.required` · status **live** · cost Included*

> Recall pages this bot's browser saw before — this session or earlier ones. Returns the newest archived page photos: url, title, what the page showed (visible_text), what you aimed (aim), the options that were in an open list, and why it was captured (capture_reason: navigate, snapshot, hop, type_unseen, widget_open). Use it to check how a page looked last time, which name a field really printed, or what a list offered. Filter with query (a substring of url, title or text); limit defaults to 5, max 40. Never returns raw HTML.

**Parameters**

```json
{
  "type": "object",
  "properties": {
    "query": {
      "type": "string",
      "description": "Substring to match in url, title or visible text."
    },
    "limit": {
      "type": "integer",
      "description": "Newest N photos (default 5, max 40)."
    },
    "session": {
      "type": "string",
      "description": "Only photos of this browser session ref (optional)."
    }
  },
  "required": []
}
```

**Result** — {photos: [{trace_id, ts, session_ref, url, title, capture_reason, tool_name, aim, visible_text, visible_text_truncated, options?: {label, total, virtualized, names}, open_widgets?}], count} — the newest archived page photos of THIS bot, newest first. Never raw HTML.

**Errors / edges** — A platform error returns {status:'error', message}. An empty list means nothing was archived yet (the owner may have switched the page archive off, or the Talent declared browser.record: off).

**Example**

```json
{
  "query": "Summary",
  "limit": 3
}
```

→

```json
{
  "photos": [
    {
      "trace_id": 41,
      "ts": "2026-09-03 09:09:07",
      "session_ref": "sess-9",
      "url": "https://portal/summary",
      "title": "Summary",
      "capture_reason": "hop",
      "tool_name": "browser_click",
      "aim": "role=button[name=\"Summary\"]",
      "visible_text": "Summary\nCity Rivertown\nNext",
      "visible_text_truncated": false
    }
  ],
  "count": 1
}
```

**Authoring notes** — Your own browsing history, this session or earlier ones: how a page looked last time, which name a field really printed, what a list offered. capture_reason is navigate, snapshot, hop, type_unseen or widget_open. limit is capped at 40 (the archive ring). Reading is always allowed; editing your Talent from what you learn is the Talent's own declaration.

### `browser_save_profile` — Save browser sign-in on close

*first-party tool · request via `tools.required` · status **live** · cost Included*

> Mark this signed-in window so the cookie jar saves when the window closes. Does not save now. Other sessions still see the last snapshot until then. A persist-false window cannot save — open a signed-in window first.

**Result** — {ok: true, saved: false, when:'on_close'} — the window is marked so the cookie snapshot writes when it closes. It does not save now.

**Errors / edges** — {ok:false, error:'no_session'} → open a signed-in window first. {ok:false, error:'cannot_persist'} → this window is persist-false; open a signed-in persist window. Plus a platform {status:'error'}.

**Example**

```json
{}
```

→

```json
{
  "ok": true,
  "saved": false,
  "when": "on_close"
}
```

**Authoring notes** — Call after a verified human login. Other sessions still see the last snapshot until this window closes.

### `browser_clear_profile` — Forget saved browser sign-in

*first-party tool · request via `tools.required` · status **live** · cost Included*

> Forget this bot's saved browser sign-in (the whole cookie snapshot). This is not disconnect_login (website passwords). After clear, the next window starts signed out. Never print a profile id.

**Result** — {ok: true, exists: false} — the saved cookie snapshot is gone. Website passwords stay.

**Errors / edges** — A platform error returns {status:'error', message}.

**Example**

```json
{}
```

→

```json
{
  "ok": true,
  "exists": false
}
```

**Authoring notes** — This is not disconnect_login. After clear, the next window starts signed out. Never print a profile id. The owner can also Clear on OtenyBot Details.

## Host a website

### `host_website` — Host a website

*first-party tool · request via `tools.required` · status **live** · cost Included*

> Put a web app you're running INSIDE this box on the public internet at https://<name>.oteny.bot — a landing page, a small shop, a booking page, or a full site (e.g. Odoo-in-a-box). Use this when the user asks you to 'put it online', 'host my website', or 'make it public'. FIRST start the app so it listens on 0.0.0.0:<port> (NOT 127.0.0.1, or the tunnel can't reach it), pick a free port in 1024–65535 (never 2222), then call this with that `local_port`. Pass an optional `site_slug` for the subdomain (3–30 chars, lowercase letters/digits/hyphens; defaults to your bot's id). The site is PUBLIC to anyone with the link, served over our brand-quarantined oteny.bot domain — CONFIRM with the owner before the first publish. Pass an optional `ensure_cmd` (a shell command that (re)starts your app) so we can auto-restart it if it goes down. Returns the public `url` and a `status` (provisioning → active within a minute). After hosting, ALWAYS give the URL back to the user. Use `unhost_website` to take it down, `list_hosted_websites` to see what's live.

**Parameters**

```json
{
  "type": "object",
  "properties": {
    "local_port": {
      "type": "integer",
      "description": "The port your app listens on inside the box, 1024–65535 (not 2222). The app MUST bind 0.0.0.0, not 127.0.0.1."
    },
    "site_slug": {
      "type": "string",
      "description": "Optional subdomain (3–30 chars: lowercase letters, digits, hyphens). Defaults to your bot's id. The public site is <site_slug>.oteny.bot."
    },
    "ensure_cmd": {
      "type": "string",
      "description": "Optional shell command that (re)starts your app, run if the site is detected down (self-heal)."
    }
  },
  "required": [
    "local_port"
  ]
}
```

**Result** — {url, status} — status starts 'provisioning' and turns 'active' within about a minute (poll with list_hosted_websites). Relay the url once that poll reports edge_reachable. While reachable_from_box_only is true the public name does not resolve yet, so say so instead of promising a link.

**Errors / edges** — {error: 'pass `local_port` — the port your app binds (1024–65535, not 2222). Make sure the app listens on 0.0.0.0, not 127.0.0.1.'} · a metered-cap refusal. A 502 on the live site almost always means the app bound 127.0.0.1 instead of 0.0.0.0.

**Example**

```json
{
  "local_port": 8080,
  "site_slug": "my-shop",
  "ensure_cmd": "cd ~/shop && ./run.sh"
}
```

→

```json
{
  "url": "https://my-shop.oteny.bot",
  "status": "provisioning"
}
```

**Authoring notes** — The site is PUBLIC — the bot must confirm with the owner before the first publish. The app must bind 0.0.0.0 (all interfaces).

### `unhost_website` — Take a website down

*first-party tool · request via `tools.required` · status **live** · cost Included*

> Take a public website down — the link stops working. Pass the `site_slug` you published (or omit it if you only have one site). Use when the user asks to take a site offline or make it private. You can only unhost your own sites.

**Parameters**

```json
{
  "type": "object",
  "properties": {
    "site_slug": {
      "type": "string",
      "description": "The subdomain to take down (omit if you only host one site)."
    }
  },
  "required": []
}
```

**Result** — A confirmation object; the public link stops working.

**Errors / edges** — Only the shared platform-error set. Owner-scoped to the bot's own sites.

**Example**

```json
{
  "site_slug": "my-shop"
}
```

→

```json
{
  "ok": true
}
```

**Authoring notes** — Omit site_slug when the bot hosts exactly one site.

### `list_hosted_websites` — List hosted websites

*first-party tool · request via `tools.required` · status **live** · cost Included*

> List the public websites you're hosting (url, status, health, port), so you can answer 'what have I put online?' or pick one to take down. Side-effect-free.

**Result** — The bot's hosted sites: rows carrying url, status, health, port, plus edge_reachable and reachable_from_box_only. Those two are the platform's own verdict on the PUBLIC name — they outrank anything you fetch yourself, because a tool call of your own succeeding says nothing about the owner being able to open the site. Side-effect-free.

**Errors / edges** — Only the shared platform-error set.

**Example**

```json
{}
```

→

```json
{
  "sites": [
    {
      "url": "https://my-shop.oteny.bot",
      "status": "active",
      "health": "ok",
      "port": 8080
    }
  ]
}
```

### `set_site_maintenance_page` — Brand the maintenance page

*first-party tool · request via `tools.required` · status **live** · cost Included*

> Set the branded page visitors see while your site is briefly down — during a deploy, a restart, or an outage. Without this they get Oteny's default 'we'll be right back' page; with it they get yours. Pass `html` (a COMPLETE self-contained HTML document, max 8000 characters, INLINE CSS only — no images, fonts, scripts or links to your own site, because your site is exactly what is unreachable at that moment). Pass an empty `html` to go back to the Oteny default. Optional `site_slug` (defaults to your only site). The page is served by our edge, not by your box, so it still appears when the box itself is down. Served at HTTP 503 so search engines never index it.

**Parameters**

```json
{
  "type": "object",
  "properties": {
    "html": {
      "type": "string",
      "description": "Complete self-contained HTML (≤8000 chars, inline CSS only). Empty string restores the Oteny default page."
    },
    "site_slug": {
      "type": "string",
      "description": "Optional site slug."
    }
  },
  "required": [
    "html"
  ]
}
```

**Result** — {ok, site_slug, using_default} — the page is live at the edge within a minute. `using_default: true` means the Oteny default is in use (you sent an empty `html`).

**Errors / edges** — {error: 'that page is N characters — the limit is 8192 …'} when the HTML is too long · {error: 'no site of yours matched …'} for an unknown slug.

**Example**

```json
{
  "html": "<!DOCTYPE html><html><body><h1>Back in a moment</h1></body></html>",
  "site_slug": "my-shop"
}
```

→

```json
{
  "ok": true,
  "site_slug": "my-shop",
  "using_default": false
}
```

**Authoring notes** — Served by Cloudflare, not by the box — so it still appears when the box itself is down. Must be ONE self-contained document with inline CSS: no images, fonts or scripts, because the site hosting them is what is unreachable. Served at HTTP 503 so it is never indexed.

### `attach_site_domains` — Attach a custom domain

*first-party tool · request via `tools.required` · status **live** · cost Included*

> Attach a customer's own domain (vanity hostname) to an already-hosted site. Pass `site_slug` plus `domain` (example.com expands to example.com + www) or an explicit `hostnames` list. Returns CNAME instructions — the customer must point DNS at customers.oteny.bot (NEVER at <slug>.oteny.bot — that causes Cloudflare Error 1014). Preferred when the customer's DNS supports apex CNAME flattening (e.g. Cloudflare): attach apex + www. Whenever the customer's DNS forbids CNAME at the root (@) — e.g. Route 53, GoDaddy, Namecheap, TransIP — attach only `www.example.com` here and call `enable_apex_redirect` for our included HTTPS apex redirect (A + AAAA records, no extra cost). SSL is automatic once DNS validates. Use list_site_domains to poll status.

**Parameters**

```json
{
  "type": "object",
  "properties": {
    "site_slug": {
      "type": "string",
      "description": "The hosted site subdomain (e.g. pioneer) already online."
    },
    "domain": {
      "type": "string",
      "description": "Apex domain to attach (example.com → example.com + www.example.com)."
    },
    "hostnames": {
      "type": "array",
      "items": {
        "type": "string"
      },
      "description": "Explicit hostnames (e.g. [\"www.example.com\"] for AWS-only www)."
    }
  },
  "required": [
    "site_slug"
  ]
}
```

**Result** — {ok, site_slug, cname_target, domains[], skipped[]} — each domain row has hostname + ssl/dns status. ALWAYS tell the owner to CNAME at cname_target (customers.oteny.bot), never at <slug>.oteny.bot.

**Errors / edges** — {error: missing site_slug/domain} · no active site · hostname taken · cap (4 custom hostnames per site).

**Example**

```json
{
  "site_slug": "my-shop",
  "domain": "example.com"
}
```

→

```json
{
  "ok": true,
  "site_slug": "my-shop",
  "cname_target": "customers.oteny.bot",
  "domains": [
    {
      "hostname": "example.com",
      "status": "pending_dns"
    },
    {
      "hostname": "www.example.com",
      "status": "pending_dns"
    }
  ],
  "skipped": []
}
```

**Authoring notes** — domain=example.com expands to apex + www. Preferred DNS when supported: apex CNAME flattening (e.g. Cloudflare). When DNS forbids CNAME at @ (e.g. Route 53, GoDaddy, Namecheap, TransIP): attach www here and call enable_apex_redirect for our included A + AAAA HTTPS redirect. SSL is automatic once DNS validates — poll with list_site_domains.

### `detach_site_domain` — Remove a custom domain

*first-party tool · request via `tools.required` · status **live** · cost Included*

> Remove a custom domain from a hosted site. Pass the `hostname` (and optional `site_slug`). The public vanity URL stops working after detach completes.

**Parameters**

```json
{
  "type": "object",
  "properties": {
    "hostname": {
      "type": "string",
      "description": "The vanity hostname to remove."
    },
    "site_slug": {
      "type": "string",
      "description": "Optional site slug filter."
    }
  },
  "required": [
    "hostname"
  ]
}
```

**Result** — {ok, hostname, status} — the vanity URL stops after detach completes.

**Errors / edges** — Only the shared platform-error set. Owner-scoped.

**Example**

```json
{
  "hostname": "www.example.com",
  "site_slug": "my-shop"
}
```

→

```json
{
  "ok": true,
  "hostname": "www.example.com",
  "status": "reaping"
}
```

### `list_site_domains` — List custom domains

*first-party tool · request via `tools.required` · status **live** · cost Included*

> List custom domains on your hosted sites (status, SSL, DNS CNAME target). Optional `site_slug` filter. Side-effect-free.

**Parameters**

```json
{
  "type": "object",
  "properties": {
    "site_slug": {
      "type": "string",
      "description": "Optional site slug filter."
    }
  },
  "required": []
}
```

**Result** — {domains: [{hostname, status, ssl_status, cname_target, …}]} — side-effect-free DNS/SSL status for vanity hostnames.

**Errors / edges** — Only the shared platform-error set.

**Example**

```json
{
  "site_slug": "my-shop"
}
```

→

```json
{
  "domains": [
    {
      "hostname": "www.example.com",
      "status": "active",
      "ssl_status": "active",
      "cname_target": "customers.oteny.bot"
    }
  ]
}
```

### `enable_apex_redirect` — Enable apex HTTPS redirect

*first-party tool · request via `tools.required` · status **live** · cost Included*

> Enable Oteny's included HTTPS redirect for a bare apex domain (e.g. https://example.com -> https://www.example.com or https://<slug>.oteny.bot). Included at no extra cost. Use this whenever the customer's DNS provider cannot CNAME-flatten the root (@) — e.g. Route 53, GoDaddy, Namecheap, TransIP, Strato — or when redirecting a bare domain straight to `<slug>.oteny.bot`. Defaults to `www.<domain>` when `www.<domain>` is attached on the site, otherwise `<slug>.oteny.bot`. Returns static A and AAAA records (no validation CNAME). Third-party redirect targets are not allowed. Poll `list_site_domains` for status.

**Parameters**

```json
{
  "type": "object",
  "properties": {
    "domain": {
      "type": "string",
      "description": "The bare apex domain to redirect (e.g. example.com)."
    },
    "site_slug": {
      "type": "string",
      "description": "Hosted site slug (optional if the bot only hosts one site)."
    },
    "target_host": {
      "type": "string",
      "description": "Optional target hostname owned by this site (e.g. www.example.com or <slug>.oteny.bot). Defaults to www.<domain> when attached, else <slug>.oteny.bot."
    }
  },
  "required": [
    "domain"
  ]
}
```

**Result** — {ok, site_slug, hostname, redirect_target_host, domain, dns[]} — returns static A and AAAA records for the domain apex (@), with no validation CNAME. Included at €0 extra.

**Errors / edges** — missing domain · no active site · ambiguous_site · bad_hostname · reserved_hostname · not_apex_domain · invalid_target_host (third-party targets refused) · hostname_taken · too_many_hostnames.

**Example**

```json
{
  "site_slug": "my-shop",
  "domain": "example.com"
}
```

→

```json
{
  "ok": true,
  "site_slug": "my-shop",
  "hostname": "example.com",
  "redirect_target_host": "www.example.com",
  "dns": [
    {
      "type": "A",
      "name": "@",
      "hostname": "example.com",
      "value": "15.197.211.217"
    },
    {
      "type": "A",
      "name": "@",
      "hostname": "example.com",
      "value": "76.223.65.243"
    },
    {
      "type": "AAAA",
      "name": "@",
      "hostname": "example.com",
      "value": "2600:9000:a61e:f543:c12a:94f9:ffcc:ce20"
    },
    {
      "type": "AAAA",
      "name": "@",
      "hostname": "example.com",
      "value": "2600:9000:a716:ca03:528d:f2a7:2864:7f8a"
    }
  ]
}
```

**Authoring notes** — Defaults to www.<domain> when attached on this site, otherwise <slug>.oteny.bot. Third-party redirect targets are never allowed. Poll list_site_domains until status is active.

### `disable_apex_redirect` — Disable apex HTTPS redirect

*first-party tool · request via `tools.required` · status **live** · cost Included*

> Disable an included apex HTTPS redirect on one of your hosted sites. Removes the domain from the redirect edge and deletes its certificate. Owner-scoped and idempotent.

**Parameters**

```json
{
  "type": "object",
  "properties": {
    "hostname": {
      "type": "string",
      "description": "The bare apex domain to stop redirecting (e.g. example.com)."
    },
    "site_slug": {
      "type": "string",
      "description": "Optional site slug filter."
    }
  },
  "required": [
    "hostname"
  ]
}
```

**Result** — {ok, hostname, status} — removes the apex redirect from the edge and deletes its certificate.

**Errors / edges** — Only the shared platform-error set. Owner-scoped and idempotent.

**Example**

```json
{
  "hostname": "example.com",
  "site_slug": "my-shop"
}
```

→

```json
{
  "ok": true,
  "hostname": "example.com",
  "status": "detaching"
}
```

## Local services

### `register_service` — Register a local service

*first-party tool · request via `tools.required` · status **live** · cost Included*

> Register a local service or daemon so it starts again after a box bounce — Postgres, Odoo, a worker, any long-running process you started inside this box. Writes ~/.hermes/services.d/<name>. Pass `name` (a short token) and `command` (the shell line that starts the service; safe to re-run). Does not publish a public URL — use host_website when the owner also asked for that. There is no systemd in this box; do not write unit files.

**Parameters**

```json
{
  "type": "object",
  "properties": {
    "name": {
      "type": "string",
      "description": "Keep-alive name (letters, digits, dot, underscore, hyphen)."
    },
    "command": {
      "type": "string",
      "description": "Shell command that (re)starts the service. Must be idempotent."
    }
  },
  "required": [
    "name",
    "command"
  ]
}
```

**Result** — {ok, name, path, command} — one keep-alive file under ~/.hermes/services.d/<name>. Idempotent.

**Errors / edges** — {ok: false, error: 'pass `name` — …'} when the name is empty or a path. {ok: false, error: 'pass `command` — …'} when the command is empty.

**Example**

```json
{
  "name": "postgres",
  "command": "sh ~/.hermes/skills/talents/postgres/scripts/ensure_postgres.sh"
}
```

→

```json
{
  "ok": true,
  "name": "postgres",
  "path": "/home/hermes/.hermes/services.d/postgres",
  "command": "sh ~/.hermes/skills/talents/postgres/scripts/ensure_postgres.sh"
}
```

**Authoring notes** — Does not publish a public URL. Use host_website only when the owner also asked for that. There is no systemd in the box.

### `unregister_service` — Unregister a local service

*first-party tool · request via `tools.required` · status **live** · cost Included*

> Stop auto-starting a local service after a bounce. Removes ~/.hermes/services.d/<name>. Does not kill a process that is already running. Use only when the owner asked to stop the local stack.

**Parameters**

```json
{
  "type": "object",
  "properties": {
    "name": {
      "type": "string",
      "description": "The keep-alive name to remove."
    }
  },
  "required": [
    "name"
  ]
}
```

**Result** — {ok, name, removed} — removed is true when a file was present.

**Errors / edges** — {ok: false, error: 'pass `name` of the service to unregister.'}

**Example**

```json
{
  "name": "postgres"
}
```

→

```json
{
  "ok": true,
  "name": "postgres",
  "removed": true
}
```

**Authoring notes** — Does not kill a process that is already running.

### `list_services` — List local services

*first-party tool · request via `tools.required` · status **live** · cost Included*

> List local services registered to start after a bounce (name and command). Side-effect-free. Answers 'what will come back after a restart?'.

**Result** — {ok, services: [{name, command}, …]} — side-effect-free.

**Errors / edges** — None on the happy path.

**Example**

```json
{}
```

→

```json
{
  "ok": true,
  "services": [
    {
      "name": "postgres",
      "command": "sh ~/.hermes/skills/talents/postgres/scripts/ensure_postgres.sh"
    }
  ]
}
```

### `register_copy_hook` — Register a copy hook

*first-party tool · request via `tools.required` · status **coming** · cost Included*

> Register a copy hook for software you installed in this box that holds an identity or talks to the outside: an API key or login of its own, a webhook, a mail, payment or messaging account. The owner can make a new bot from a backup of this one; before that copy serves anyone, the box runs every copy hook once, in name order, before any service starts. The hook gives the software in the copy its own identity and switches its outside links off, so the copy never acts as this bot. Keep the settings, so the owner can switch each link back on. The hook reads OTENY_COPY_KIND: `new_bot` or `test` is a second bot (new identity, links off); `restore` is this same bot put back to an older backup (keep its identity; only undo work the live bot already did after that backup). Writes ~/.hermes/copy_hooks.d/<name>. Pass `name` (a short token; hooks run in name order) and `command` (the shell line; safe to run twice). A non-zero exit stops the copy before any service starts, so exit non-zero when a link is still on. Output goes to a log in the box, never to the owner. Do not register a hook for software with no identity and no outside link.

**Parameters**

```json
{
  "type": "object",
  "properties": {
    "name": {
      "type": "string",
      "description": "Copy hook name (letters, digits, dot, underscore, hyphen)."
    },
    "command": {
      "type": "string",
      "description": "Shell command the copy runs once. Must be safe to run twice."
    }
  },
  "required": [
    "name",
    "command"
  ]
}
```

**Result** — {ok, name, path, command} — one copy hook file under ~/.hermes/copy_hooks.d/<name>. Idempotent.

**Errors / edges** — {ok: false, error: 'pass `name` — …'} when the name is empty or a path. {ok: false, error: 'pass `command` — …'} when the command is empty.

**Example**

```json
{
  "name": "20-mailer",
  "command": "python3 ~/mailer/copy_hook.py"
}
```

→

```json
{
  "ok": true,
  "name": "20-mailer",
  "path": "/home/hermes/.hermes/copy_hooks.d/20-mailer",
  "command": "python3 ~/mailer/copy_hook.py"
}
```

**Authoring notes** — A box that first starts as a copy runs every copy hook once, in name order, before any service starts, with OTENY_COPY_KIND (new_bot, restore or test), OTENY_COPY_FROM_AT and OTENY_BOT_REF set. A non-zero exit stops the copy. The output stays in a log in the box.

### `unregister_copy_hook` — Unregister a copy hook

*first-party tool · request via `tools.required` · status **coming** · cost Included*

> Remove a copy hook you registered. Removes ~/.hermes/copy_hooks.d/<name>. Use only when the software it covers is gone from this box.

**Parameters**

```json
{
  "type": "object",
  "properties": {
    "name": {
      "type": "string",
      "description": "The copy hook name to remove."
    }
  },
  "required": [
    "name"
  ]
}
```

**Result** — {ok, name, removed} — removed is true when a file was present.

**Errors / edges** — {ok: false, error: 'pass `name` of the copy hook to unregister.'}

**Example**

```json
{
  "name": "20-mailer"
}
```

→

```json
{
  "ok": true,
  "name": "20-mailer",
  "removed": true
}
```

### `list_copy_hooks` — List copy hooks

*first-party tool · request via `tools.required` · status **coming** · cost Included*

> List the copy hooks a copy of this bot runs (name and command, in run order). Side-effect-free. `00-odoo` is the platform's own hook for the Odoo in this box; leave it alone.

**Result** — {ok, copy_hooks: [{name, command}, …]} — side-effect-free, in run order.

**Errors / edges** — None on the happy path.

**Example**

```json
{}
```

→

```json
{
  "ok": true,
  "copy_hooks": [
    {
      "name": "00-odoo",
      "command": "exec python3 \"$HOME/.hermes/copy_hooks.lib/odoo_copy_hook.py\""
    }
  ]
}
```

## Share a file as a link

### `publish_file` — Share a file as a link

*first-party tool · request via `tools.required` · status **live** · cost Included*

> Publish a file you've produced to a public, shareable web link (a 'drop'). Use this whenever you've made an artifact the user should open in a browser or share with someone who isn't in this chat — an HTML page or dashboard, a chart or image, a PDF, a CSV/spreadsheet, a screenshot, an archive (.zip/.tar.gz), or any other file (any type, up to 20 MB). It's your built-in way to put a file online — reach for it rather than uploading to an outside file host. Pass the local `file_path` you wrote it to; you get back a public URL (CORS-open, so images embed anywhere, deep-links/players work, and the link works for anyone). Optionally pass `expiry_days` for a throwaway link (default: it stays available as long as your bot does). For a quick paste-bin, pass `text` or `html` inline instead of a file. To restrict access, pass a `password` — the user opens the link and types it to view; note a password-protected file is NOT embeddable (use it for private viewing, not `<img>` embeds). Prefer this over pasting large file contents into chat. After publishing, ALWAYS give the returned URL back to the user in your reply (never a local path). Use `unpublish_file` to take a drop down, `list_published_files` to see what you've published.

**Parameters**

```json
{
  "type": "object",
  "properties": {
    "file_path": {
      "type": "string",
      "description": "Local path to the file you wrote and want to publish."
    },
    "expiry_days": {
      "type": "integer",
      "description": "Optional: auto-expire the link after N days (default: keep while the bot lives)."
    },
    "password": {
      "type": "string",
      "description": "Optional: require this password to view (relay it to the user). A protected file is not embeddable."
    },
    "file_name": {
      "type": "string",
      "description": "Optional friendly download name (defaults to the file's basename)."
    },
    "text": {
      "type": "string",
      "description": "Optional inline plain text to publish instead of a file."
    },
    "html": {
      "type": "string",
      "description": "Optional inline HTML to publish instead of a file."
    }
  },
  "required": []
}
```

**Result** — {url, expires_at?} — the public share link (CORS-open unless password-protected). ALWAYS relay the url to the user; a local path is useless to them.

**Errors / edges** — {error: "could not read '<path>': …"} · {error: 'file is larger than 20 MB — too big to publish'} · a metered-cap refusal (the owner must top up). Password-protected files are not embeddable.

**Example**

```json
{
  "file_path": "/home/user/report.html",
  "expiry_days": 7
}
```

→

```json
{
  "url": "https://drop.oteny.bot/ab12/report.html",
  "expires_at": "2026-07-19"
}
```

**Authoring notes** — For a file YOUR BOT produced locally. A file the REMOTE cloud browser downloaded goes through browser_download instead. Inline modes: pass text= or html= instead of file_path (a paste-bin).

### `unpublish_file` — Take a link down

*first-party tool · request via `tools.required` · status **live** · cost Included*

> Take down a file you previously published with publish_file — the link stops working. Pass the `url` you got back (or its `id`). Use when the user asks to delete/remove a drop or revoke a shared link. You can only unpublish your own files.

**Parameters**

```json
{
  "type": "object",
  "properties": {
    "url": {
      "type": "string",
      "description": "The drop URL to take down."
    },
    "id": {
      "type": "string",
      "description": "The drop id (alternative to url)."
    }
  },
  "required": []
}
```

**Result** — A confirmation object; the link stops working.

**Errors / edges** — {error: "pass the file's `url` (or `id`) to unpublish."} when neither is given. Owner-scoped: you can only unpublish your own files.

**Example**

```json
{
  "url": "https://drop.oteny.bot/ab12/report.html"
}
```

→

```json
{
  "ok": true
}
```

### `list_published_files` — List shared files

*first-party tool · request via `tools.required` · status **live** · cost Included*

> List the files you've published (url, name, size, when, expiry, whether password-protected), so you can answer 'what have I shared?' or pick one to unpublish. Side-effect-free.

**Result** — The bot's published drops: rows carrying url, name, size, created, expiry, password-protected flag. Side-effect-free.

**Errors / edges** — Only the shared platform-error set (temporarily unavailable / cap).

**Example**

```json
{}
```

→

```json
{
  "files": [
    {
      "url": "https://drop.oteny.bot/ab12/report.html",
      "name": "report.html",
      "size": 18234,
      "protected": false
    }
  ]
}
```

## Connect your accounts

### `connect_account` — Connect an account (API key)

*first-party tool · request via `tools.required` · status **live** · cost Included*

> Create a secure, single-use link the user opens to hand you an API key or token for another service (use when they want to connect an account, e.g. 'connect my OpenWeather key'). Never ask for the key in chat. Pass a human-readable `label` (including the service and account/scope shown on the form, e.g. 'GitHub token (acme/docs)') and the MOST SPECIFIC UPPER_SNAKE_CASE `env_var` possible in `<SERVICE>_<ACCOUNT_OR_SCOPE>_<KIND>` form (e.g. `GITHUB_ACME_TOKEN`, `GITHUB_ACME_DOCS_TOKEN`, `STRIPE_ACME_LIVE_KEY`, `ODOO_SALES_PASSWORD`) — never a bare provider or generic name like `GITHUB`, `TOKEN`, or `API_KEY`, and avoid taking a global slot like `GITHUB_TOKEN` for one account (when a CLI reads a fixed var like `GH_TOKEN`, pass `GH_TOKEN="$GITHUB_ACME_TOKEN" gh ...` inline per command; use an unscoped canonical name only when a delivered Talent explicitly mandates that exact name). Send the user the returned link. After they submit, call `credential_status` for that env_var — it picks the value up and reports `process_ready`, usually in the same turn they tell you they are done. Do not mint a second link for the same secret. If this refuses with `already_delivered` or `already_connected`, a working credential is already stored: ASK THE OWNER whether to replace it, and when they agree call this tool AGAIN with `rotate: true` — the refusal carries that exact argument in `retry_with`. Calling again without it repeats the same refusal.

**Parameters**

```json
{
  "type": "object",
  "properties": {
    "label": {
      "type": "string",
      "description": "Specific service and account/scope shown on the connect form, e.g. 'GitHub token (acme/docs)' or 'OpenWeather (personal)' — never just 'GitHub'."
    },
    "env_var": {
      "type": "string",
      "description": "Most specific UPPER_SNAKE_CASE env var possible: `<SERVICE>_<ACCOUNT_OR_SCOPE>_<KIND>`, e.g. `GITHUB_ACME_TOKEN`, `GITHUB_ACME_DOCS_TOKEN`, or `STRIPE_ACME_LIVE_KEY`. Never a bare word like `GITHUB` or generic `API_KEY`; bind fixed CLI vars inline (`GH_TOKEN=\"$GITHUB_ACME_TOKEN\"`) unless a Talent requires an exact name."
    },
    "rotate": {
      "type": "boolean",
      "description": "Replace a credential that was already delivered. Ask the owner first — the current one stops working."
    }
  },
  "required": [
    "label",
    "env_var"
  ]
}
```

**Result** — {ok: true, url, expires_minutes: 30, label, env_var} — a secure single-use link (30-min expiry). Relay the url; the key the owner enters is delivered to the bot's environment as `env_var` and NEVER transits chat.

**Errors / edges** — {ok: false, reason} for: an empty label · env_var not UPPER_SNAKE_CASE · a reserved/managed env_var (pick a provider-specific name) · too many open links (ask the owner to complete one or let it expire, then retry). Plus the shared platform set.

**Example**

```json
{
  "label": "OpenWeather",
  "env_var": "OPENWEATHER_API_KEY"
}
```

→

```json
{
  "ok": true,
  "url": "https://oteny.com/connect/ab12cd",
  "expires_minutes": 30,
  "label": "OpenWeather",
  "env_var": "OPENWEATHER_API_KEY"
}
```

**Authoring notes** — NEVER ask for an API key in chat — mint the link instead. Free. A website LOGIN (username + password) goes through connect_login. Call credential_status FIRST: one variable gets ONE link, and asking twice returns the same link with reused: true rather than a second one. A variable already delivered refuses with reason: already_delivered, and one the owner has already granted refuses with reason: already_connected — ask the owner, then retry with rotate: true.

### `oauth_connect` — Connect an account (sign in)

*first-party tool · request via `tools.required` · status **live** · cost Included*

> Ask the owner to connect a third-party account by SIGNING IN at that provider — one link, one sign-in, nothing to paste back. Use this FIRST for any provider Oteny has registered; `connect_account` is for a raw API key the owner copies from a settings page. Pass the provider `code` (e.g. `basecamp`, `google`). Send the owner the `url` it returns and then END YOUR TURN: they sign in, the platform completes the exchange, and it messages them — and you — when the account is live. Never ask the owner to copy an address bar back into chat. If it refuses with an unknown provider, that provider has no OAuth app registered: fall back to the sign-in the skill documents, and say so.

**Parameters**

```json
{
  "type": "object",
  "properties": {
    "provider": {
      "type": "string",
      "description": "Registered provider code, lower-case, e.g. basecamp."
    }
  },
  "required": [
    "provider"
  ]
}
```

**Result** — {ok: true, url, name, provider, env_var, account_wide_only, expires_minutes} — a start link the owner opens to SIGN IN at the provider. The control plane takes the redirect and exchanges the code, so nothing on the box has to stay alive across the owner's browser trip. The access token is then leased to the box under `env_var`.

**Errors / edges** — {ok: false, reason} for: an unknown provider (nobody has registered an OAuth app for it — fall back to the sign-in the skill documents) · a provider that is not oauth2_code · a missing client_id · a connection name that is revoked or purged (connect under a fresh name). Plus the shared platform set.

**Example**

```json
{
  "provider": "basecamp"
}
```

→

```json
{
  "ok": true,
  "url": "https://oteny.com/oauth/start/eyJ0eXAi",
  "name": "basecamp",
  "provider": "basecamp",
  "env_var": "BASECAMP_ACCESS_TOKEN",
  "account_wide_only": true,
  "expires_minutes": 30
}
```

**Authoring notes** — Free. This is the FIRST offer for any registered provider — prefer it over connect_account, and never over a paste of the provider's redirect URL. Send the url and END THE TURN: the owner signs in, the platform finishes, and it messages them when the account is live. account_wide_only true means the grant covers the owner's whole account at that provider, not one project — say so before they sign in.

### `credential_status` — Check a connected account

*first-party tool · request via `tools.required` · status **live** · cost Included*

> Check whether you already hold a credential, BEFORE you mint a connect link. Pass the UPPER_SNAKE_CASE `env_var`. Returns metadata only, never the value: `odoo_state` is what the platform records, `local_ready` is whether this bot was handed the credential, and `process_ready` is whether it is loaded right now. `odoo_state` is one of: `none` (nothing exists — mint a link), `pending` (a link is with the owner, unfilled), `submitted` (they filled it; the platform is delivering), `leased` (THE PLATFORM HOLDS THEIR SECRET AND THIS BOX DOES NOT YET), `delivered` (this box has it). This tool also PICKS THE CREDENTIAL UP: when the platform holds one this box does not, it fetches it before it answers, so `process_ready` true is the normal reply right after the owner says they are done. What to do with each: `process_ready` true — use the secret NOW, in this turn, and do not mint. `pending` or `submitted` — the owner already has a link and has not filled it; send that same one and wait. `leased` with `process_ready` still false — the pickup was refused, and `pickup` names why (`auth` means the credential no longer works, so ask the owner to reconnect; anything else is temporary, so say one sentence and END YOUR TURN). Do not poll, do not mint a second link, and do not tell the owner the link expired. Mint only when `odoo_state` is `none`, or the owner asked you to replace a credential that works.

**Parameters**

```json
{
  "type": "object",
  "properties": {
    "env_var": {
      "type": "string",
      "description": "UPPER_SNAKE_CASE env var to report on, e.g. OPENWEATHER_API_KEY."
    }
  },
  "required": [
    "env_var"
  ]
}
```

**Result** — {ok: true, env_var, odoo_state: none|pending|submitted|leased|delivered, box_resolved, local_ready, process_ready, credential_id} — metadata only, NEVER the value. odoo_state is what the platform records, and delivered means THIS BOX HAS IT; leased means the platform holds the owner's secret and this box has not picked it up yet. local_ready is whether this bot was handed the credential; process_ready is whether it is loaded in the running process right now. A revoked grant also reports connection + connection_state.

**Errors / edges** — {ok: false, reason} for a missing env_var. Plus the shared platform set.

**Example**

```json
{
  "env_var": "OPENWEATHER_API_KEY"
}
```

→

```json
{
  "ok": true,
  "env_var": "OPENWEATHER_API_KEY",
  "odoo_state": "delivered",
  "local_ready": true,
  "process_ready": true,
  "credential_id": 196
}
```

**Authoring notes** — Free. Call it BEFORE connect_account. It also PICKS THE CREDENTIAL UP: when the platform holds a leased value this box does not, the box fetches it before answering, so process_ready true is the normal reply right after the owner finishes. process_ready true means use the secret NOW, in this turn. pending or submitted means a link is already with the owner — send that one and wait. leased with process_ready still false means the pickup was refused and `pickup` names the class: auth is a dead credential (ask the owner to reconnect), anything else is temporary (one sentence, END THE TURN). Polling it, or minting a second link, is the hh00452 failure.

### `disconnect_account` — Forget a connected account

*first-party tool · request via `tools.required` · status **coming** · cost Included*

> Release a connected credential this bot no longer needs: it leaves this bot's environment now, and the platform revokes it, so neither keeps it. Pass the UPPER_SNAKE_CASE `env_var`. Use it when a secret served a one-time job (for example a person's password you set and checked for them), or when the owner says to forget an API key or account. It ends the WHOLE connection: every variable in `released` stops working, and using it again needs a new connect link. Returns names only, never a value. Do not write the variable name into memory. `provider_note` says what the release cannot do (an API key stays valid at the provider until the owner rotates it there); pass that on. For a saved WEBSITE login use `disconnect_login` instead.

**Parameters**

```json
{
  "type": "object",
  "properties": {
    "env_var": {
      "type": "string",
      "description": "UPPER_SNAKE_CASE env var to release, e.g. ETHAN_ODOO_PASSWORD."
    }
  },
  "required": [
    "env_var"
  ]
}
```

**Result** — {ok: true, env_var, connection, state: 'revoked', already_revoked, released: [names], process_ready: false, provider_note?} — the credential has left the bot's environment, and the platform has revoked its connection, so neither keeps it. NAMES only, never a value.

**Errors / edges** — {ok: false, reason} for: env_var_required · protected (a platform variable, never a connected account) · not_connected (no connection leases that variable; nothing changed) · unreachable (the platform did not answer; nothing changed, try once more later) · a refusal the platform names. still_in_env_file true on success means an older setup also wrote the value into the bot's .env file, and it comes back next turn until support removes that line.

**Example**

```json
{
  "env_var": "ETHAN_ODOO_PASSWORD"
}
```

→

```json
{
  "ok": true,
  "env_var": "ETHAN_ODOO_PASSWORD",
  "connection": "ethan-odoo-password",
  "state": "revoked",
  "already_revoked": false,
  "released": [
    "ETHAN_ODOO_PASSWORD"
  ],
  "process_ready": false
}
```

**Authoring notes** — Free. Release a secret as soon as its one job is done — a password you set and checked for a person is the common case — so the bot does not keep it. It ends the whole connection: every name in `released` stops working, and using the account again needs a new connect_account link. Relay provider_note: an API key stays valid at the provider until the owner rotates it there. Never write the variable name into memory. A saved website login is disconnect_login.

### `connect_login` — Remember a website login

*first-party tool · request via `tools.required` · status **live** · cost Included*

> Create a secure, single-use link the user opens to **save a website login** (username + password, and optionally a 2FA setup key) so you sign in automatically on future visits — use when the user wants you to *remember* a login for a site (e.g. 'stay logged in to my bank', 'remember my Marktplaats login'). Never ask for the password in chat; you never see it. Pass a human-readable `label` (the site/account name) and the site's `domain` (e.g. example.com). After they submit, future browser sessions sign in automatically. For a one-time login use `browser_request_human` instead.

**Parameters**

```json
{
  "type": "object",
  "properties": {
    "label": {
      "type": "string",
      "description": "Site/account name shown on the form, e.g. 'My bank'."
    },
    "domain": {
      "type": "string",
      "description": "The website to save the login for, e.g. example.com."
    }
  },
  "required": [
    "label",
    "domain"
  ]
}
```

**Result** — {ok: true, url, expires_minutes: 30, label, origin} — a secure single-use link where the owner saves username + password (and optionally a 2FA setup key). The bot NEVER sees the credentials; every future browser visit to that origin signs in automatically.

**Errors / edges** — {ok: false, reason} — a missing website address, or too many open links (30-min expiry). On a bot without saved-login support the name is unknown ({error:"unknown tool 'connect_login'"}) → use browser_request_human. Plus the shared platform set.

**Example**

```json
{
  "label": "Marktplaats",
  "domain": "marktplaats.nl"
}
```

→

```json
{
  "ok": true,
  "url": "https://oteny.com/connect/ef34gh",
  "expires_minutes": 30,
  "label": "Marktplaats",
  "origin": "https://www.marktplaats.nl"
}
```

**Authoring notes** — For RECURRING logins ('remember my X login'); a one-time login is browser_request_human. `label` may be omitted (derived from the domain). Free. Compose with the delivered oteny-remember-login skill on the box.

### `list_logins` — List saved logins

*first-party tool · request via `tools.required` · status **live** · cost Included*

> List the websites the user has saved a login for, so you can answer 'what logins have I saved?'. Returns the site origins only — never any passwords. Side-effect-free.

**Result** — {origins: ['https://example.com', …]} — the sites with a saved login, origins ONLY (never a password); [] when none. Side-effect-free, free.

**Errors / edges** — Only the shared platform set (a storage fault surfaces as {error:'tool call failed'}).

**Example**

```json
{}
```

→

```json
{
  "origins": [
    "https://www.marktplaats.nl"
  ]
}
```

### `disconnect_login` — Forget a login

*first-party tool · request via `tools.required` · status **live** · cost Included*

> Remove a saved website login. Pass `domain` to forget one site, or `all: true` to forget every saved login — **confirm with the user before forgetting all**. Use when the user says 'forget my X login' or 'forget all my logins'.

**Parameters**

```json
{
  "type": "object",
  "properties": {
    "domain": {
      "type": "string",
      "description": "Site to forget, e.g. example.com."
    },
    "all": {
      "type": "boolean",
      "description": "Forget every saved login (confirm first)."
    }
  },
  "required": []
}
```

**Result** — One site: {ok: true, removed: ['<origin>']}. all:true: {removed: [<every origin>]} — note this branch carries no `ok` key.

**Errors / edges** — Neither arg given → {ok: false, reason: 'name the site to forget, e.g. example.com.'}. Plus the shared platform set.

**Example**

```json
{
  "domain": "marktplaats.nl"
}
```

→

```json
{
  "ok": true,
  "removed": [
    "https://www.marktplaats.nl"
  ]
}
```

**Authoring notes** — CONFIRM with the user before all:true (it forgets every saved login). Free.

## Out of the box

### `switch_persona` — Smart model switching

*first-party tool · request via `tools.required` · status **live** · cost Included*

> Escalate to a stronger model for ONE error-prone task, then switch back. Call this FIRST when starting a task named in your 'Model routing' table (e.g. finding or verifying real bookable listings, rentals, tickets, or offers), with the table's task slug. The switch takes effect from your NEXT message — so after calling it, announce it to the user and END your reply; do the task in the following message. It uses credits faster and stays on until you call this again with done=true — do that as soon as the task is delivered so ordinary chat stays cheap. Never switch for plain conversation, and never call it repeatedly for the same task.

**Parameters**

```json
{
  "type": "object",
  "properties": {
    "task": {
      "type": "string",
      "description": "The task slug from your Model routing table, e.g. 'live-inventory'."
    },
    "done": {
      "type": "boolean",
      "description": "true when the task is finished — switches back to the default model."
    }
  },
  "required": [
    "task"
  ]
}
```

**Result** — {success, task, model, message} — the `message` is the user announcement the bot relays (mandatory: escalation is never silent). done=true returns the drop-back confirmation.

**Errors / edges** — {error: 'unknown_task'} → only the tasks in the bot's Model-routing table are valid. {error: 'not_available'} → this bot has no escalation tasks (a restricted Talent never does). {error: 'rate_limited'} → stay on the current model; switching per message wastes credits.

**Example**

```json
{
  "task": "live-inventory"
}
```

→

```json
{
  "success": true,
  "task": "live-inventory",
  "model": "builder",
  "message": "Now using the builder model for this task\u2026"
}
```

**Authoring notes** — Platform-managed: the task map comes from the fleet policy plus each Talent's declared `task_escalations`; a Talent never calls this for plain chat. Sticky per task — switch once, finish, then done=true. The switch itself is free; the stronger model burns credits faster while it's on.

### `talent_lesson` — Lessons for the Talent author

*first-party tool · request via `tools.required` · status **live** · cost Included*

> Keep a lesson for EVERY tenant of a delivered Talent, for the Talent's author. A delivered Talent (a skill under skills/talents/) is read-only on this box, so do not patch it: call this tool instead. Use it for a class lesson, a rule that would help any business that runs this Talent (for example 'a research question in a Leads group is not a lead capture'). Do NOT use it for a fact about this owner, their people or their data: that goes in the Talent's own data folder (overrides.md) or in memory. One lesson per call, one or two sentences, in English, with no customer names, emails or numbers.

**Parameters**

```json
{
  "type": "object",
  "properties": {
    "talent": {
      "type": "string",
      "description": "The Talent's slug: its directory name under skills/talents/ (for example crm-bot)."
    },
    "lesson": {
      "type": "string",
      "description": "The lesson, one or two sentences, phrased as a rule for every tenant."
    }
  },
  "required": [
    "talent",
    "lesson"
  ]
}
```

**Result** — {recorded: true, file, line} — one `- YYYY-MM-DD <lesson>` line was appended to ~/.hermes/data/<slug>/lessons.md.

**Errors / edges** — {recorded: false, reason} → an unknown Talent slug, an empty lesson, a lesson over 500 characters, or a full file. {recorded: false, duplicate: true} → the file already keeps this lesson; nothing to do.

**Example**

```json
{
  "talent": "crm-bot",
  "lesson": "A research question in a Leads group is not a lead capture."
}
```

→

```json
{
  "recorded": true,
  "file": "~/.hermes/data/crm-bot/lessons.md",
  "line": "- 2026-10-07 A research question in a Leads group is not a lead capture."
}
```

**Authoring notes** — Platform-managed: a delivered Talent is read-only on the box, so a lesson for every tenant of it goes here, and the log harvest sends it to the Talent's author when the Talent is Oteny-authored. A fact about one owner belongs in the Talent's overrides.md or in memory. Free.

### `cron` — Schedule tasks

*built-in toolset · request via `toolset_contribution` · status **live** · cost Included*

**Result** — Scheduled jobs the bot creates run on its own machine (an in-process scheduler); each fire is a normal agent turn.

**Errors / edges** — A job on an archived/paused bot does not fire until it returns.

**Authoring notes** — Declare for bots that watch/remind/report on a schedule. Compose with the delivered oteny-cron-authoring skill on the box.

### `memory` — Long-term memory

*built-in toolset · request via `toolset_contribution` · status **live** · cost Included*

**Result** — Long-term memory across conversations (the bot remembers the owner, preferences, ongoing context).

**Errors / edges** — —

**Authoring notes** — On a Talent with restricted self-learning the platform turns the memory store and the memory tool off, so declaring it does nothing there. An unrestricted Talent remembers as before.

### `terminal` — Run shell commands

*built-in toolset · request via `toolset_contribution` · status **live** · cost Included*

**Result** — Arbitrary shell on the bot's own isolated machine.

**Errors / edges** — —

**Authoring notes** — A Talent with restricted tool use lists exactly the tools its job needs, and the gateway mounts nothing else. No name is refused: a Talent that lists `terminal` accepts that the model may run any shell command, and a prompt-injected bot then has a shell. A Talent that ships its own scripts lists `talent_run` instead, so the model can start only the helpers the Talent names. List the minimum and stop (restricted-talent-pattern.md §2). An unrestricted Talent (a virtual employee on its own laptop) keeps it.

### `execute_code` — Run code

*built-in toolset · request via `toolset_contribution` · status **live** · cost Included*

**Result** — Run Python/code snippets on the bot's machine.

**Errors / edges** — —

**Authoring notes** — Same discipline as terminal: the model writes the code, so a Talent that lists this accepts model-written code on the box. A Talent that only needs its own shipped scripts lists `talent_run` instead.

### `talent_run` — Run a Talent's own scripts

*built-in toolset · request via `toolset_contribution` · status **live** · cost Included*

**Result** — {exit_code, stdout, stderr, truncated} of one helper the Talent ships under `talent_run.helpers` in its agent-profile.yaml, started by name through the Talent's own runtime. Each stream is capped at 20,000 characters; a helper that runs past 300 s is killed and the result says so.

**Errors / edges** — A helper that is not listed is refused before any process starts. The tool is mounted only when a delivered Talent lists the toolset.

**Authoring notes** — The scoped runner for a Talent with restricted tool use: the model may start a listed helper with `argv` and `stdin`, and nothing else — no interpreter flag, no snippet, no path outside the list. A helper started this way may drive the live cloud-browser page of the turn through the `hh_browser` page client (browser-authoring.md). List the helpers under `talent_run.helpers` as paths relative to the Talent root.

### `skills` — Build its own skills

*built-in toolset · request via `toolset_contribution` · status **live** · cost Included*

**Result** — The bot can view/load its skills; with self-modification enabled it can also author new ones.

**Errors / edges** — —

**Authoring notes** — On a Talent with restricted self-learning the platform keeps a read floor (skill_view works — the bot can load YOUR skills) and disables creation/self-editing. You rarely need to declare this explicitly; the lock floor provides it.

### `todo` — To-do list

*built-in toolset · request via `toolset_contribution` · status **live** · cost Included*

**Result** — A per-bot task list the agent maintains across turns.

**Errors / edges** — —

**Authoring notes** — Cheap and useful for any bot that chases multi-step work across days.

### `send_message` — Proactive messages

*built-in toolset · request via `toolset_contribution` · status **live** · cost Included*

**Result** — The bot can message the owner/channel proactively (outside a reply).

**Errors / edges** — —

**Authoring notes** — Needed by watchers/escalators: anything that must speak up on its own (a cron result, an alert, an escalation).
