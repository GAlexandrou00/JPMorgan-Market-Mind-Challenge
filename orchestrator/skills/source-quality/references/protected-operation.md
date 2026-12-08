# Evidence fitness assessment

## Inputs

Apply [marketmind-core](../../marketmind-core/SKILL.md). Obtain the exact target/horizon/conventions, information cutoff, source claim or dataset, publication/access details and proposed analytical use. Consult `FORECASTING_REPO/README.md` and `README.md` for authoritative evidence/vintage conventions.

## Procedure

1. Classify evidence as direct-target, proxy or contextual. Compare variable, units, aggregation, population, horizon/date, first release/revised, seasonal adjustment, market contract/session/settlement and methodology. Explain any proxy discount or transformation rather than treating topic similarity as a match.
2. Record source identity and retrievable URL/document/data identifier, publication/update time, access/discovery time, known information cutoff, version/vintage and update frequency. Unknown provenance stays unknown. A stale estimate describes an earlier information set; decide whether it is usable as an old prior, discounted context or unsuitable for the current claim.
3. Trace primary versus second-hand claims and underlying shared information. Several reports of one announcement count as one signal. Assess independence, shared datasets/assumptions, consensus overlap and methodological transparency before combining sources.
4. Where measurable, assess archived vintage forecasting skill against relevant simple baselines at comparable lead times: bias, MAE/RMSE, error distribution, eligible sample counts, regime coverage and selection limitations. Reputation, many decimals or impressive in-sample fit do not demonstrate predictive skill. Missing measurable skill is a disclosed limitation, not proof of poor skill.
5. Distinguish a point forecast, interval, full predictive distribution and unspecified uncertainty. Translate a current point forecast into empirical outcome samples only with comparable **actual-minus-vintage-forecast errors**, using the correct resolution vintage/horizon. Investigate bias, tails, skew, dependence and regime comparability; never substitute revised historical forecasts, invented sigma or convenient Normality. Delegate construction/evaluation to [forecasting-models](../../forecasting-models/SKILL.md).
6. For market evidence, assess liquidity, risk premia, contract definitions and target mismatch; identify assumptions needed for physical probabilities. For datasets, assess missing coverage, revisions, publication availability, methodology changes and retrospective reconstruction risk.

## Output and failure handling

Return a compact evidence assessment: source/claim, direct/proxy/context category, provenance/times, target and horizon fit, freshness/vintage, skill/baseline evidence, independence/overlap, distributional content, limitations, proposed use/discount with rationale and remaining verification tasks. Qualitative judgments and actual empirical comparisons are preferable to a universal numerical quality score.

If critical provenance, target fit or availability is unverifiable, mark the claim unverified or unsuitable for that use and identify what would resolve it. Do not fabricate missing dates, skill records, independence or uncertainty. Source assessment does not select the official forecast, approve methodology, write state or override core's neutral evidence and political non-advocacy standards.
