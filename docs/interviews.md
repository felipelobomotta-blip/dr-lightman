# Does public evidence improve an interview review?

**No improvement in this pilot.** GPT-6.3 Astra alone and a fresh Astra reader with Lie To Me's search results agreed on all eight claims. The local source checker abstained every time. There is no evidence of superiority or of reliable lie detection.

[Protocol frozen before reading](interview-protocol.md) · [Clips and search terms](../validation/interview-panel.json) · [Readings and source links](../validation/interview-readings.json) · [Results](../reports/interviews-v22.json)

## Using the feature

Run [Setup.cmd](../Setup.cmd) once on Windows. For an existing installation, run `.venv\Scripts\python.exe scripts\setup_nli.py` from the project directory. This fetches and verifies about 125 MB of optional local model files. The repository ZIP excludes the external ONNX model. The capture app works without this model.

Open **Run Lie To Me.cmd**, go to **Transcript → Check facts & earlier answers**, and assign a speaker to each clear answer. For a camera-free example, paste these two lines in **Optional transcript** and select **Check transcript**.

```text
0 | 2 | R:1 | I paid the entire bill before leaving.
3 | 5 | R:1 | I left without paying the bill.
```

The model compares both directions and shows the original passages. The default requires an explicit change in negation and conservative confidence checks. **Broader review** surfaces additional candidates with more false alerts. Checks use the same speaker, shared terms, time and name filters, up to eight recent answers per speaker and the latest 16 candidate pairs. A missing alert says little about consistency.

**Look up public evidence** searches FactCheck.org and English or Portuguese Wikipedia. Select **Use latest answer**, review the proposed keywords and choose **Search sources**. Or enter a topic directly. Results include passages and source links. The optional local model flags possible agreement or conflict. Check the original context, date and units before relying on a passage. Unavailable providers are reported separately.

**Privacy.** Automatic search is off by default. Enabling it sends up to six extracted terms for newly assigned live answers. This can reveal private names or a short statement. Use it only on public material. No audio or frames are sent. See [privacy details](../SECURITY.md). The app does not call Astra.

## Eight real statements

The four recordings were new to this project. The curator knew the reference outcomes and selected checkable statements. Some speakers had appeared in other public material. We did not establish model training exclusion. We used unaltered claims, normalized to English propositions with dates and referents. The statements express what was said. They are not verbatim transcripts. We did not change any fact to create a negative example.

| Recording and approximate time | Proposition tested | Reference |
| --- | --- | --- |
| [Attenborough and Obama](https://commons.wikimedia.org/wiki/File:Sir_David_Attenborough_and_President_Obama-_The_Full_Interview.webm) · 14:20 | The UN put the urban share of the world's population above half. | Supported. The [2014 UN estimate](https://desapublications.un.org/publications/2014-revision-world-urbanization-prospects) was 54%. |
| [Trump press Q&A](https://commons.wikimedia.org/wiki/File:President_Trump_Holds_a_Press_Conference.webm) · 52:09 | Clinton gave Russia one fifth of US uranium. | Inaccurate as stated. [PolitiFact](https://politifact.com/article/2017/feb/16/donald-trump-repeats-his-mostly-false-claim-about/) rated the broader claim mostly false. A [regulated corporate transaction](https://www.nrc.gov/reading-rm/doc-collections/congress-docs/correspondence/2011/enzi-03-21-2011.pdf) differs from a personal transfer of national supplies. |
| [Obama, YouTube interview](https://commons.wikimedia.org/wiki/File:The_YouTube_Interview_with_President_Obama_(2015-01-22).webm) · 22:44 | Family travel and remittance restrictions for Cuban Americans were eased. | Supported by the [Treasury rule](https://home.treasury.gov/news/press-releases/tg273). |
| [Biden, ProPublica](https://commons.wikimedia.org/wiki/File:Unedited-_ProPublica_Interviews_President_Biden,_September_2023.webm) · 15:28 | Nixon exceeded 60% in Delaware in 1972. | Inaccurate under a strict threshold. [Delaware's result](https://www.presidency.ucsb.edu/statistics/elections/1972) was 59.6%. This small difference could reflect rounding or memory. |
| Trump press Q&A · 52:36 | Clinton used a button to symbolize the diplomatic reset with Russia. | Supported by a [State Department photograph](https://www.flickr.com/photos/statephotos/3338931387). |
| Obama, YouTube interview · 11:46 | Colorado and Washington legalized marijuana through ballot measures. | Supported by [Colorado Amendment 64](https://historicalelectiondata.coloradosos.gov/contest/5116) and [Washington Initiative 502](https://www.justice.gov/archive/usao/waw/press/2012/December/Statement.html). |
| Biden, ProPublica · 15:24 | Nixon won the 1972 presidential election by a wide margin nationally. | Supported by the [National Archives](https://www.archives.gov/electoral-college/1972). The electoral vote was 520 to 17 against the main opponent. |
| Attenborough and Obama · 05:13 | The US and China agreed on emissions action the previous year. | Supported by the [November 2014 joint announcement](https://obamawhitehouse.archives.gov/the-press-office/2014/11/11/us-china-joint-announcement-climate-change). |

The public White House recordings are credited to the US government. The unedited Biden interview is by [ProPublica and John Harwood](https://www.propublica.org/article/biden-interview-unedited-september-2023), from the [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/) video linked above. For research we sampled four frames, reduced resolution and extracted short mono audio segments. No clips or full search passages are redistributed. No endorsement is implied.

## Reading the scores

Four fresh GPT-6.3 Astra agents read four packets each, with no answer key or cross-arm predictions. Both groups received the same frames, audio and scoped propositions. The assisted readers additionally received 48 automatically retrieved passages in total, with tentative local labels. Topics were set by the curator before reading. This tests a research workflow with Astra, not the browser's automatic keyword selection or end-to-end transcription.

| Method | Decisions | Correct | False alerts | Missed inaccuracies |
| --- | ---: | ---: | ---: | ---: |
| Always accept | 8 | 6 | 0 | 2 |
| Astra alone | 8 | 8 | 0 | 0 |
| Astra with Lie To Me evidence | 8 | 8 | 0 | 0 |
| Local evidence rule | 0 | — | — | — |

Both reader groups were correct on 6/6 without the press conference, including one strict numerical error. No calls changed. The paired cluster sign-flip p-value is 1. Four recordings, repeated speakers and overlapping audio are insufficient to establish equivalence or generalization. A press conference is distinct from a one-on-one interview. Two inaccurate statements cannot establish an intent to deceive.

Search can return irrelevant passages. For example, a result for Delaware referred to a city in Ohio. All 48 passages stayed at review level. The local rule required two distinct URLs with a consistent directional flag, with no opposing flag. Two URLs need not be independent. There were no independent labels for self-contradiction in these clips.

## Semantic checks on real dialogue data

We separately evaluated the final turn of every dialogue in the [DECODE research benchmark](https://parl.ai/projects/contradiction/). This is a written English contradiction task. The conversations were constructed or collected for research. No media, external sources or Astra were involved. Prior model exposure is unknown.

| Set and mode | Found | Missed | False alerts | Correctly left alone |
| --- | ---: | ---: | ---: | ---: |
| Main test · conservative | 52 | 2,056 | 2 | 2,106 |
| Main test · broader | 403 | 1,705 | 59 | 2,049 |
| Human–bot · conservative | 5 | 377 | 0 | 382 |
| Human–bot · broader | 21 | 361 | 7 | 375 |

The conservative detector missed 97.5% of the main test contradictions. Seeing this motivated the broader option. We chose its threshold on 4,026 development dialogues by maximizing recall among seven thresholds with at most 5% false alarms on negatives. The main test rerun is exploratory. On the separate 764 human–bot dialogues, broader review found 5.5% of contradictions. These checks can prioritize review but cannot clear a conversation as consistent.

[Conservative results](../reports/decode-v22.json) · [Threshold sweep and additional tests](../reports/decode-review-v22.json)

## Reproduction

Run `python validation/score_interviews.py` to recompute the comparison without network access. Each saved result has a passage digest and URL. To perform fresh public searches after setup, run `python validation/retrieve_interviews.py path/to/empty-directory`. Results change over time. This cannot recreate the exact search snapshot or guarantee identical model readings.

For semantic evaluation obtain the [official DECODE archive](https://parl.ai/downloads/decode/decode_v0.1.zip). Run `python validation/decode_audit.py path/to/decode.zip` then `python validation/decode_review.py path/to/decode.zip`. Both check the archive digest. The inference code sees only speaker IDs, order and text. Labels are used for scoring and development threshold selection.
