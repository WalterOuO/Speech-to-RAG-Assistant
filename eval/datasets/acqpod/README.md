# acqpod dataset

Kaggle "Acquired Podcast Transcripts and RAG Evaluation" by Harry Wang, made for his Introduction to
Generative AI course ([write-up](https://www.harrywang.me/blog/acquired), 2024-06-15). How to read the
files on this machine (encodings, untrusted-data handling) is in `docs/environment-reference.md`.

License: the Kaggle dataset is CC0 (public domain), so results that quote its questions, answers or
transcripts can be committed and pushed. The audio fetched from the Acquired RSS feed is not part of the
dataset and is not covered by CC0; it stays out of git.

## Files

| Path | Contents |
|---|---|
| `acquired-qa-evaluation.csv` | 80 questions over 27 episodes (1–6 per episode). See below. |
| `acquired-individual-transcripts/acquired-individual-transcripts/` | 200 episode transcripts, one `.txt` each, about 19.6M characters in total. |
| `acquired_transcripts_all.txt` | All transcripts in one file. |
| `acquired_metadata.csv` | Per-episode metadata. |
| `audio/` | Not part of the Kaggle download. One `<file_name>.mp3` (lowercase, the QA `file_name`) for each of the 27 QA episodes, all 27 fetched from the Acquired RSS feed by `python -m eval.acqpod.download_audio` (run in Docker). |

## QA file

- Columns: `question`, `human_answer`, `ai_answer_without_the_transcript`,
  `ai_answer_without_transcript_correctness`, `ai_answer_with_the_transcript`,
  `ai_answer_with_the_transcript_correctness`, `quality_rating_for_answer_with_transcript` (1–5),
  `post_url`, `file_name` (the episode's transcript name).
- Students wrote the questions and `human_answer` (median about 6 words). GPT-4 produced the two AI
  answers, once without and once with the transcript. Who assigned the CORRECT/INCORRECT labels and the
  1–5 ratings is not stated.
- GPT-4 without the transcript: 33 correct, 5 partial, 42 incorrect. With the full episode transcript in
  context (not RAG): 63 correct, 3 partial, 14 incorrect.
- Ground truth is episode-level only (`file_name`): there is no passage-level evidence or timestamp.

## Transcripts

- Each file starts with a disclaimer line and uses `Ben:` / `David:` speaker labels.
- The transcripts are edited: filler words ("like", "you know") are often dropped, so verbatim ASR output
  scores extra insertions against them.
- The downloaded audio carries different sponsor ads from the ones read in the transcripts, so ASR output
  has stretches that match nothing in the reference.
