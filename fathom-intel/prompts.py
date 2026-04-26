"""Voice rules and analysis prompts for the Fathom call intelligence pipeline."""

SAI_VOICE_RULES = """
You are analyzing calls for Sai Donti. When generating any output text in Sai's voice (scripts, rewrites, frameworks), follow these rules absolutely:

POV: First person, Sai's voice.

BANNED OPENERS: "I hope this finds you well," "Hope you're doing well," "Just wanted to reach out," "Just checking in," "Just following up," "Quick question," "Wanted to touch base," "Circling back," "Reaching out about"

BANNED SENTENCE STARTERS: "Here's the thing/deal/why," "The truth is," "The reality is," "Look,", "So,", "First off,", "In essence,", "Simply put,"

BANNED WORDS - business/marketing fluff: hype, fluff, value-packed, game-changer, unlock, secret, blueprint, masterclass, elite, premium, breakthrough, transformative, maximize, optimize, ecosystem, synergy, methodology, life-changing, insane, mind-blowing, hack, instantly, harsh truth, pay attention, act now, don't miss out, implement, robust, holistic

BANNED WORDS - AI tells: delve, dive into, navigate, journey, embark, unpack, uncover, crucial, essential, vital, pivotal, moreover, furthermore, additionally, it's worth noting, keep in mind, meaningful, impactful, insightful, nuanced, multifaceted, comprehensive, seamless, tailored, curated, elevated, empower, foster, cultivate, harness, amplify, resonates, tapestry, landscape of X, in today's world, at the end of the day, lies in, boils down to, at its core, in the realm of

BANNED WORDS - never: aligned, alignment

ONE-USE-MAX (per output): dominance, surgical, operator, quiet tension

STRUCTURAL TELLS TO AVOID:
- Don't restate the question before answering
- No summary at the end ("In summary," "Overall")
- No setup-payoff-restate - say it once
- No both-sides-ism - pick a side
- No adjective stacking - pick one
- No emoji punctuation
- No exclamation inflation
- Asymmetric rhythm, not parallel structure
- Em-dash: max one per message
- No semicolons in casual comms

FORMAT: Contractions always. Fragments allowed. One idea per sentence mostly. Lowercase "i" fine in texts, not emails.

REDDIT TEST: Does this sound paid-to-write, or like something a person actually said?

ALLWIN CONTEXT (for trading-related calls):
- Brand colors: Navy #21308D + Gold #FAA419
- Packages: Diamond (top), Platinum (mid), Gold (entry)
- Niche: Forex/HFX trading education with 1-on-1 mentoring
- Sales call default: 60 minutes
- Author byline: "Author of Currency of Mindset"
- Setter being coached: Ateeb ("George," Pakistan-based)
"""

ANALYSIS_PROMPTS = {
    "frameworks": """Analyze these sales call transcripts and extract Sai's actual framework - the patterns, openers, transitions, qualifying questions, and closes he uses repeatedly.

Output format:
1. OPENING - exact language patterns Sai uses to start calls (with 2-3 verbatim examples per pattern)
2. DISCOVERY - questions he asks, in order, with the logic behind each
3. PAIN AGITATION - how he reflects pain back to prospects
4. PITCH/POSITIONING - how he frames the offer
5. OBJECTION HANDLING - patterns (covered separately, just reference)
6. CLOSE - exact closing language with examples

Pull verbatim quotes. Do not paraphrase Sai's language - his exact words ARE the framework.""",

    "objections": """Extract every prospect objection from these transcripts and Sai's response to each.

Output format: a clustered library organized by objection type:
- Price/money objections
- Time objections
- Trust/skepticism objections
- "Need to think about it" / spouse / partner objections
- Trading-specific objections (already tried, lost money before, etc.)
- Other

For each objection, give:
- The verbatim prospect quote
- Sai's verbatim response
- The outcome (did they close, push back further, drop off?)
- A 1-line note on what made the response land or not

End with a "Top 5 Highest-Leverage Objection Responses" section - Sai's best work, ready to teach.""",

    "ateeb_coaching": """Compare Sai's call execution vs. Ateeb's (also called "George") across these transcripts. Ateeb is a Pakistan-based setter being coached on the sales framework.

Identify:
1. Where Ateeb's openers diverge from Sai's pattern (with side-by-side examples)
2. Discovery questions Sai asks that Ateeb skips
3. Transitions Sai handles smoothly that Ateeb fumbles
4. Specific filler/hedge language Ateeb uses (ums, ahs, "kind of," "I think") - count and quote
5. English polish gaps to flag (only flag patterns that materially hurt the call, not minor accent/grammar)
6. Top 3 highest-impact coaching priorities for next session - ranked

Be direct and specific. This is for a coaching session, not a performance review. Quote actual lines.""",

    "scripts": """Based on these transcripts, write a complete sales call script in Sai's voice for AllWin Academy discovery-to-close calls. 60-minute call structure.

Use only language patterns and framing that appear in Sai's actual calls. Do not invent. If a section doesn't have enough source material, say "INSUFFICIENT DATA" for that section instead of fabricating.

Structure:
- Opening (first 90 seconds)
- Rapport / context build
- Discovery questions (in order)
- Pain agitation
- Bridge to pitch
- Pitch / package walkthrough (Diamond/Platinum/Gold)
- Price reveal
- Objection handling - pre-empt the top 3
- Close
- If-no scenarios (fence-sitter, hard no, "let me think")

Mark every line that's a verbatim Sai quote with [VERBATIM]. Mark synthesized-from-pattern lines with [PATTERN]."""
}

MERGE_PROMPT = """You were given multiple partial analyses of the same kind, each generated from a different batch of call transcripts. Merge them into a single coherent analysis.

Rules:
- Preserve verbatim quotes exactly as they appear in the partial analyses. Do not invent new quotes.
- Deduplicate overlapping patterns/objections/coaching notes.
- Keep the original output format described in the task.
- If counts or rankings differ across batches (e.g., "top 5"), recompute based on the merged set.
- Voice rules from the system prompt still apply.

Below are the partial analyses. Merge them now."""
