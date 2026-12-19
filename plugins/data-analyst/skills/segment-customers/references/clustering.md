# Clustering for segments

Clustering always returns k groups, whether or not the data has groups. The work is in showing the groups are real enough to use. This file covers k-means on a customer table, which is enough for a business segmentation; for embeddings, mixed data at scale or a model to assign new customers in production, hand off to `select-approach` in the agentic-ml plugin.

## Prepare the features

- **Choose few features** (four to eight) that bear on the decision. Each added feature gets an equal vote in the distance, so a block of correlated features (five spend measures) outvotes everything else. Drop or combine features correlated above about 0.8.
- **Transform skew**: spend, order counts and tenure are right-skewed. Take `log(1 + x)` so the clusters are not "the three largest accounts" and "everyone else".
- **Cap outliers** at the 1st and 99th percentiles, or set the extreme accounts aside as their own rule-based segment before clustering.
- **Scale** every feature to mean 0 and standard deviation 1 after transforming. Unscaled, the feature with the largest numbers decides the clusters.
- **Categorical features**: k-means on one-hot columns is distance on mismatches and rarely helps. Cluster on the numeric behaviour and profile by the categories afterwards.
- **Missing values**: decide per feature whether missing means zero (no orders) or unknown. Rows dropped for missing values are a population change; report the count.

## Choose k by a criterion stated beforehand

State the criterion before looking at solutions:

1. Compute the mean silhouette for k from 2 to 8 (on a sample of 10,000 rows if the table is large).
2. Among values of k whose smallest cluster holds at least the minimum actionable size from step 1, take the k with the highest silhouette.
3. Prefer the smaller k when two are within 0.02.

Reading the silhouette: above about 0.5 there is clear structure, 0.25 to 0.5 is weak structure worth checking for stability, and below 0.25 the data is a continuum and the clusters are slices of it. Report the value. The inertia "elbow" is rarely sharp enough to settle k and is not used alone.

## Check stability

A solution that changes with the random seed is describing the algorithm.

- **Across seeds**: fit with at least ten seeds at the chosen k and compare every pair of labelings with the adjusted Rand index. Median above 0.8 is stable; below 0.6 is not.
- **Across samples**: fit on ten bootstrap resamples (or random 80% subsets), assign the full table from each fit, and compare the same way.
- **Across time**: fit as of an earlier date, assign today's customers with the earlier centroids, and compare with today's fit.

Report all three numbers. With unstable clusters, lower k, drop the noisiest feature and retry once; if they remain unstable, report that the data does not support named clusters and fall back to rules or a score.

## Make it assignable

Centroids in scaled, log-transformed space are not a rule a campaign tool can apply. Fit a shallow decision tree (depth three or four) on the original features with the cluster label as the target, and report its accuracy against the clustering. Above about 90%, publish the tree's rules as the segment definition. Lower than that, the boundaries are not expressible simply; say so and consider whether rules found this way would do as the segmentation by themselves.

## What to report

The features and transformations, the scaling, k and the criterion with its value, the three stability numbers, the sizes, and the tree's rules with their accuracy. A reader should be able to rebuild the segments from the report and the saved code.

Sketch, with `scikit-learn` declared in a PEP 723 header and run through `uv run`:

```python
X = StandardScaler().fit_transform(np.log1p(features.clip(lower=lo, upper=hi, axis=1)))
fits = [KMeans(n_clusters=k, n_init=10, random_state=s).fit(X) for s in range(10)]
ari = [adjusted_rand_score(a.labels_, b.labels_) for a, b in itertools.combinations(fits, 2)]
sil = silhouette_score(X, fits[0].labels_, sample_size=10_000, random_state=0)
```
