# Evaluating the filter

The rule engine provides the baseline. Review a representative set of flagged, passing and inconclusive cases using a known, independent expected outcome. In the dashboard, choose **Confirmed issue** or **No issue**. Use **Pending** if ground truth is unknown. Reviewing only flagged cases makes it impossible to estimate the baseline's missed issues on the wider case population.

Give each target or independent scenario family a stable group name. Keep repeated runs and near-duplicates together. Use data from one group for the held-out evaluation and other groups for training. Choose the score threshold before inspecting the held-out results. For real target evaluation, document version, ground-truth source, applicable checks and coverage. Count documented issues that lack evidence separately, or include a policy case and a verified issue label so they count as misses.

Export selected labeled runs using `python -m apiguard dataset --runs RUN_A RUN_B --out artifacts/labeled.json`. Choose a single run of repeated cases to avoid duplicate group/ID pairs. Then supply the dataset and holdout group to the evaluate command in the README.

Logistic regression learns from **candidate findings in training groups**. Inputs include the check type, HTTP status class, number of recorded facts and field count. Training requires confirmed issues and false alarms among those candidates. Evaluation includes **all reviewed holdout cases**. A below-threshold candidate changes the filtered prediction, while an issue missed by the rules stays a false negative. Original findings stay available.

The two confusion matrices show true positives, true negatives, false positives and false negatives. Precision is TP/(TP+FP), recall is TP/(TP+FN), and false-positive rate is FP/(FP+TN). A metric with a zero denominator is reported as null. Offline analysis time includes reading and analyzing the inputs and optional scoring. The per-operation mean divides that time by the number of declared operations. It is not a measurement of API response time.

The included nine example labels are invented to exercise the pipeline. The two synthetic groups demonstrate the output format and a missed case. Their scores cannot support a claim about detection quality or false-positive reduction on real APIs.
