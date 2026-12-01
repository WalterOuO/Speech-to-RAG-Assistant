"""One short summary per episode, for the chunk header (contextual retrieval, light version).

A transcript is far longer than the LLM's context, so each SEGMENT_WORDS-word segment is summarized
first and the partial summaries are then merged into one of at most MAX_SUMMARY_WORDS words: one LLM
call per segment plus one, i.e. about a dozen per episode, instead of one per chunk. The prompts carry
only the transcript text.
"""
import re
from typing import Callable

SEGMENT_WORDS = 2500
MAX_SUMMARY_WORDS = 50

SEGMENT_PROMPT = (
    "Summarize this part of a business podcast transcript in 3 sentences: the company, people and events "
    "discussed. Reply with the summary only.\n\n{text}"
)
MERGE_PROMPT = (
    f"Combine these partial summaries of one podcast episode into one summary of at most {MAX_SUMMARY_WORDS} "
    "words naming the company and the main topics. Reply with the summary only.\n\n{text}"
)
_THINK = re.compile(r"<think>.*?</think>", re.S)


def _ask(llm: Callable[[str], str], prompt: str) -> str:
    return _THINK.sub("", llm(prompt)).strip()


def summarize_episode(transcript: str, llm: Callable[[str], str]) -> str:
    words = transcript.split()
    segments = [" ".join(words[i:i + SEGMENT_WORDS]) for i in range(0, len(words), SEGMENT_WORDS)]
    partial = [_ask(llm, SEGMENT_PROMPT.format(text=s)) for s in segments]
    merged = _ask(llm, MERGE_PROMPT.format(text="\n".join(f"- {p}" for p in partial)))
    # the header goes in front of every chunk of the episode, so a long reply must not swamp the chunks
    return " ".join(merged.split()[:MAX_SUMMARY_WORDS])
