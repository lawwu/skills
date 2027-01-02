# Statistics in plain language

A translation is right when a reader who acts on the plain sentence makes the decision they would have made had they understood the statistic. Each row gives the plain form and the caveat that has to survive it. The example numbers show the shape of the sentence; in a story each is a slot.

## Results

| The result | Say | Keep | Avoid |
|---|---|---|---|
| A 95% interval of 0.4 to 1.6 points around a lift of 1.0 | "Conversion rose by about 1 point. The data is consistent with anything from 0.4 to 1.6." | Both ends, in the same sentence as the estimate | "Rose by 1.0 points" alone; "we are 95% sure the lift is 1.0" |
| An interval that crosses zero | "We cannot tell from this test whether it helped or hurt. The effect is somewhere between a 0.3 point drop and a 1.1 point gain." | That no direction is shown | "No effect"; "a small gain"; "trending positive" |
| p = 0.03 | "A difference this large would be unusual if the change did nothing." | That it is evidence, with a size and an interval beside it | "97% chance it works"; "proven" |
| p = 0.20 with a small sample | "The test was too small to tell. It could detect a lift of 2 points or more; the lift we saw was 0.8." | What the test could have detected | "No difference"; "it failed" |
| Statistically significant but tiny | "The difference is real and small: 0.1 points, worth about X a year at the base case." | The size, in the reader's units | "Significant improvement" |
| Many segments tested, one stands out | "Of 12 segments we looked at, one showed a gain. With that many looks, one such result is expected by chance, so treat it as a lead to test." | How many comparisons were made | Reporting the one segment as a finding |
| A correlation | "Customers who use feature A renew more often. We have not shown that the feature causes it; heavier users may simply use more features." | The most plausible other explanation, named | "Feature A drives renewal" |
| Before and after, no control | "Conversion rose after the launch. Traffic mix and the season changed in the same weeks, so we cannot say how much of the rise is the launch." | What else changed | "The launch increased conversion by" |
| A regression coefficient | "Comparing customers alike in plan and tenure, each extra seat goes with about 40 more in monthly revenue." | "Alike in" what was controlled for, and that it is an association | "Each seat adds 40" |
| A forecast | "We expect about 12,000 orders next month, most likely between 10,500 and 13,500, if the last year's pattern holds." | The range and the condition it rests on | A single number; a forecast drawn like history |
| A model's accuracy | "Of the customers it flags, about 7 in 10 do churn; it misses about 4 in 10 of those who churn." | Both kinds of error, as counts of people | "85% accurate" |
| A median and a mean that differ | "A typical order is 42; a few very large orders pull the average up to 68." | Which one the reader should plan with | "The average order is 68" alone |
| A percent change of a percent | "From 4.0% to 5.0%, a rise of 1 point (a quarter more orders from the same traffic)." | Points and relative change both named | "Up 25%" for a rate, with no base |
| A small sample | "9 of 14 trial accounts converted. That is too few to put a rate on." | The raw counts | "64% conversion" |

## Method

Explain a method by what it compares, in the order the reader would ask:

1. What was compared with what ("users who saw the new page with users who saw the old one, assigned at random").
2. Over what period and population, and who was left out.
3. The one choice that most affects the result ("we counted an order if it was paid within 7 days").
4. One real limitation and what it does to the conclusion.

Leave the mechanics (the test's name, the software) to the method section. Name a technique only when the reader will be asked about it, and then say in a clause what it does.

## Words that claim more than the evidence

| The word | Use it only when |
|---|---|
| caused, drove, led to, because | A controlled comparison supports it. Otherwise "after", "goes with", "alongside" |
| proves, confirms | Almost never. "Supports", "is consistent with" |
| significant | It is a statistical statement and the size is given beside it. Otherwise "large", "meaningful", with the number |
| no effect, no difference | The interval is narrow around zero. Otherwise "could not detect" |
| all, always, never | The data covers every case |
| will | It is a commitment. For a forecast, "we expect", with the range |
| typical, average | The statistic (median or mean) is the one the sentence implies |
| up to | Give the range, since "up to" names only the best case |
