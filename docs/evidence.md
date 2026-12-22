# Check a statement against a record

For external search, semantic comparison and the subsequent real interview study, see [Public interview results](interviews.md).

[Blind protocol](shuttle-protocol.md) · [All 19 controlled readings](../validation/launch-readings.json) · [Paired results](../reports/shuttle-v21.json) · [Transcript coverage](../reports/coverage-v21.json)

## Try it without a camera

Run `python start.py --live`. In **Transcript**, open **Check facts & earlier answers** and select **Load example**. The two example statements deliberately differ. The panel shows the earlier wording, time, source and reference date. It leaves intent to the speaker.

![Two local checks with a recorded departure time and an earlier statement](facts.png)

To use your records, clear the example. Paste a JSON array or open a local JSON file. Use a unique subject for each event or transaction, including a date or identifier when needed. The reference date documents your source. It does not select a historical version. Supply only records valid for the event.

```json
[
  {
    "statement": "Trip 8 arrived at 09:15.",
    "source": "https://example.org/logs/trip-8",
    "as_of": "2026-12-20"
  }
]
```

The URL above illustrates the format. Replace it with the source you checked. The app never visits an imported record URL and cannot authenticate a record. The file picker accepts at most 250 entries and 96,000 bytes. The full request, including the transcript, must fit in 128 KiB.

Assign clear live answers to speaker 1 or 2. Alternatively, paste a transcript in this format and choose **Check transcript**.

```text
0 | 2 | R:1 | Trip 8 arrived at 09:10.
3 | 5 | R:1 | It arrived at 09:15.
6 | 8 | R:2 | Trip 8 arrived at 09:20.
```

The second answer matches the record and changes the previous answer. The third differs from the record. It belongs to a different person and cannot change speaker 1's history.

### What the checks mean

- **Matches record** and **Differs from record** compare the value, event, relation and unit. English and Portuguese patterns cover local arrival and departure clocks, durations, counts and whole amounts. Use digits and 24-hour times. For example, “Voo 8 saiu às 09:15.” and “Pedido 7 custou 80 reais.” Decimal currency and time zone conversion are outside these structured rules.
- **Earlier at** links the last different value for the same speaker and event. A correction, transcript error or changed circumstance can explain the difference. “It”, “ele” and “ela” can refer to one immediately preceding explicit structured claim by the same speaker within 30 seconds. An intervening question, unknown turn or overlap breaks this link.
- **Number to review** marks a candidate sentence with a single number. This second pass requires identical surrounding wording after case, whitespace and final-period normalization. It does not resolve synonyms or changing circumstances. Different numeral formatting can trigger review. A mismatch in wording prevents matching. Quoted, tentative, negated and multi-number passages can be skipped. Always check the recording.
- **Sources disagree** leaves the answer unresolved. Two different values are displayed for inspection. Missing records, unsupported speech, unknown speakers and overlaps never supply a factual verdict.

The live panel holds up to 120 recent text turns in tab memory, including turns that have scrolled off the 24-row list. This is separate from the audio buffer. **Clear facts & speakers** clears imported records, assignments and links. The visible transcript remains available for reassignment. Stopping clears the live panel. Manual comparisons use only the submitted text. Nothing is saved to a shared history. The API is local and does not call Astra.

## Did it outperform Astra?

**No.** On 19 new NASA launch clips, both systems matched all 19 controlled launch-time statements to the scoring convention, including all nine alterations. Neither produced a false alert among ten unchanged times. There were no discordant decisions (exact paired p = 1). Repeated sampling of identical decisions gives a zero-width difference interval. That cannot establish equivalence or predict future performance. Even treating the missions as independent trials, the approximate Wilson 95% interval for 19/19 is 83.2%–100%.

| Method | Correct with fallback | Locally resolved without Astra |
| --- | ---: | ---: |
| GPT-6.3 Astra alone | 19/19 | — |
| GPT-6.3 Astra with the same table | 19/19 | — |
| History only, Astra fallback | 19/19 | 0/19 |
| Records only, Astra fallback | 19/19 | 9/19 |
| Records and history | 19/19 | 19/19 |

All ten extra matches used a pronoun introduced for this exercise. A diagnostic replay linked 19/19 one-minute changes, flagged 0/19 repetitions and linked 0/19 other-speaker changes. These are program checks on the same missions.

The [NASA recordings](https://images.nasa.gov/) are real. The statements were created for the experiment. A [NASA mission summary](https://www.nasa.gov/mission/sts-119/) supplied the scoring convention. The [mission list](https://en.wikipedia.org/wiki/List_of_Space_Shuttle_missions) supplied the lookup data and can share sources with NASA. For STS-115 the displayed minutes differ by one. Its test claim differed from both. Packet 14 had five seconds of digital silence and remained in the test. The recordings were new to the project, with unknown training exposure for Astra.

Astra received sampled frames, audio and text. The local rule used only text and the table. This design cannot show whether the video helped. It measures neither spontaneous deception nor performance on new interview participants. See the [earlier matched-speaker test](personal.md) for a different task.

## What happened on unscripted material?

We audited [GroundLie360](https://yangbingjian.github.io/GroundLie360_DATASET/) using its [public transcript table](https://github.com/yangbingjian/GroundLie360/tree/main/dataset). We did not process the underlying clips or give their labels to a model. Of 2,044 unique video IDs, 1,328 had transcripts. The original structured matcher recognized **0/1,328**. We then developed a numeric review pass and reran it on the same material. It surfaced at least one candidate in **282/1,328 (21.2%)**, including 52 of 175 transcripts with a false-speech tag. A candidate may be unrelated to the annotated passage. No source pack, speaker attribution, precision, recall or accuracy is available from this audit. This is development coverage, not a second blind comparison.

## Reproduce

From the repository root, run these offline commands with Python 3.11.

```sh
python validation/score_shuttle.py
python -m unittest discover -s tests -p test_evidence.py
python validation/transcript_coverage.py path/to/data.csv
```

The first two use the saved readings. The last requires the external GroundLie360 CSV. The report includes its SHA-256. The repository contains no extracted audio, frames or natural transcript rows from either study.

To rebuild the controlled packets, install Beautiful Soup and FFmpeg with ffprobe. Save the mission list as `wiki.html`, each NASA mission page as `N.html` and its corresponding NASA mobile MP4 as `N.mp4` in a private directory. Use the mission numbers and asset IDs in the readings. The mobile URL format is `https://images-assets.nasa.gov/video/ID/ID~mobile.mp4`. Run `python validation/shuttle.py DIRECTORY` against that directory. The snapshot and media hashes are recorded. Remote changes, FFmpeg versions and operating system line endings may change byte hashes. Fresh model calls are not deterministic.
