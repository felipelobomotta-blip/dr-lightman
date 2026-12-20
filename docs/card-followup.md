# Exploratory follow-up · Bounds on local corrections

Commitment before the exploratory predictions

`b568f80bd1c069edc3eb57e02cc97b5a8b3dddb7ebc8adbd4bfe5d8472bad2ca`

The primary adaptive rule scored 38/63 against Astra's 43/63. The local model transferred poorly. Keep that result and the original model frozen. For a separate exploratory comparison use the 44 remaining eligible declarations from three unused source recordings (17 games). Five of seven scored players appeared in development. This round measures performance on new recordings with familiar players. Do not pool the two comparisons.

Use the same prompt, two fresh GPT-6.3 Astra agents in batches of 22, identical packets for all methods and all 44 declarations at the same cutoff. Lower the crop for the wide shot in Retro 2 to retain faces. Preserve the primary gate as a control. Cap the local contribution at 40%, decreasing linearly to zero as Astra approaches either extreme. Further reduce that cap on disagreement when the local score is itself close to 0.5. No parameters are refitted.

Compare correct decisions and false alerts against raw Astra. With only three recordings the bootstrap interval is descriptive and unsuitable for establishing general superiority.
