import { z } from "zod";

/** Every JSON file in public/data is validated against one of these schemas. */
const meta = {
  _mock: z.boolean(),
  _dev_sample: z.boolean(),
  generated_at: z.string(),
  note: z.string(),
};
const num = z.number();
const nullableNum = z.number().nullable();
const stats = z.object({ auc: num, gini: num, ks: num, brier: num, logloss: num, mean_pred: num, observed: num, n: num });
const policy = z.object({ loans: num, realised_profit: num, realised_raroc: num, realised_eva: num, default_rate: num, expected_raroc: num });

const dumpNode: z.ZodType<unknown> = z.lazy(() =>
  z.union([
    z.object({ leaf_value: num }),
    z.object({
      split_feature: num, threshold: z.union([num, z.string()]), decision_type: z.string(), default_left: z.boolean(),
      missing_type: z.enum(["None", "Zero", "NaN"]), internal_value: num, left_child: dumpNode, right_child: dumpNode,
    }),
  ]),
);
export const dumpSchema = z.object({
  ...meta,
  feature_names: z.array(z.string()),
  objective: z.string(),
  tree_info: z.array(z.object({ tree_structure: dumpNode })).min(1),
});

export const calibratorSchema = z.discriminatedUnion("method", [
  z.object({ ...meta, method: z.literal("isotonic"), x: z.array(num), y: z.array(num) }),
  z.object({ ...meta, method: z.literal("platt"), a: num, b: num }),
]);

const formNumeric = z.object({ name: z.string(), label: z.string(), unit: z.string(), group: z.string(), min: num, max: num, default: num });
const formCategorical = z.object({ name: z.string(), label: z.string(), group: z.string(), options: z.array(z.string()), default: z.string() });

export const specSchema = z.object({
  ...meta,
  feature_names: z.array(z.string()),
  numeric: z.array(z.string()),
  categorical: z.array(z.string()),
  categories: z.record(z.string(), z.array(z.string())),
  caps: z.record(z.string(), num),
  medians: z.record(z.string(), num),
  modes: z.record(z.string(), z.string()),
  constants: z.object({ reference_rate: num, term_months: num }),
  flagged: z.array(z.string()),
  monotone: z.record(z.string(), num),
  form: z.object({ numeric: z.array(formNumeric), categorical: z.array(formCategorical), grades: z.array(z.string()) }),
  pricer_context: z.object({ unrate_at_issue: num, unrate_change_12m: num, as_of: z.string() }),
  lgd: z.object({ feature_names: z.array(z.string()), use_model: z.boolean(), grade_benchmark: z.record(z.string(), num) }),
  calibrator: z.union([
    z.object({ method: z.literal("isotonic"), x: z.array(num), y: z.array(num) }),
    z.object({ method: z.literal("platt"), a: num, b: num }),
  ]),
  finance: z.object({
    cost_of_funds: num, operating_cost: num, hurdle_rate: num, basel_confidence: num, pd_floor: num, pd_cap: num, ead_basis: z.string(),
  }),
  policy: z.object({ pd_cutoff: num, rule: z.string() }),
  pd12_ratio_by_grade: z.record(z.string(), num),
  default_month_by_grade: z.record(z.string(), num),
  term_months: num,
});

export const rawInputSchema = z.record(z.string(), z.union([z.number(), z.string(), z.null()]));
export const parityCaseSchema = z.object({
  input: rawInputSchema,
  features: z.record(z.string(), nullableNum),
  raw_score: num, pd: num, lgd: num, ead: num, ead_12m: num, el: num, k: num, capital: num, break_even_apr: num,
  reason_codes: z.array(z.string()),
});
export const paritySchema = z.object({ ...meta, cases: z.array(parityCaseSchema).min(1) });

export const kpisSchema = z.object({
  ...meta,
  auc: num, gini: num, ks: num, scorecard_auc: num, el: num, realised_loss: num, el_vs_realised: num, exposure: num, el_rate: num,
  realised_rate: num, raroc_lc: num, raroc_ours: num, raroc_uplift: num, raroc_uplift_pp: num, share_underpriced: num, capital: num,
  rwa: num, stressed_el_rate: num, baseline_el_rate: num, var_999: num, var_999_severe: num, portfolio_raroc: num, ifrs9_ecl: num,
  ifrs9_exposure: num, lgd_mae: num, lgd_mae_benchmark: num, test_default_rate: num, test_loans: num,
});

export const portfolioSchema = z.object({
  ...meta,
  by_grade: z.array(z.object({
    grade: z.string(), loans: num, exposure: num, ead: num, el: num, realised_loss: num, pd: num, lgd: num, default_rate: num,
    el_rate: num, realised_rate: num, capital: num, rwa: num, lc_apr: num, break_even: num, underpricing_bp: num,
    share_underpriced: num, portfolio_raroc: num,
  })),
});

export const frontierSchema = z.object({
  ...meta,
  frontier: z.array(z.object({
    approval_rate: num, pd_cutoff: num, expected_eva: num, expected_profit: num, raroc: num, default_rate: num, realised_eva: num, realised_raroc: num,
  })),
  pd_cutoff: num, optimal_approval_rate: num, lc_policy: policy, our_policy: policy, pd_cutoff_policy: policy,
  raroc_uplift: num, raroc_uplift_pp: num,
});

export const pricingSchema = z.object({
  ...meta,
  by_grade: z.array(z.object({
    grade: z.string(), loans: num, lc_apr: num, break_even: num, underpricing_bp: num, share_underpriced: num, raroc: num,
    exp_profit: num, capital: num, portfolio_raroc: num,
  })),
  share_underpriced: num, mean_underpricing_bp: num,
});

const mcScenario = z.object({
  shock_pp: num, mean: num, analytic_el: num, "var_0.95": num, "var_0.99": num, "var_0.995": num, "var_0.999": num, es_99: num,
  unexpected_loss_999: num, basel_capital: num, mean_vs_el_rel: num, var_minus_el_vs_basel: num,
  hist: z.object({ counts: z.array(num), edges: z.array(num) }),
});
export const stressSchema = z.object({
  ...meta,
  satellite: z.object({ b: num, se: num, ci: z.array(num), p: num, a: num, n_quarters: num, significant: z.boolean(), b_used: num, method: z.string() }),
  scenarios: z.array(z.object({ scenario: z.string(), shock_pp: num, grade: z.string(), el: num, el_rate: num, capital: num, raroc: num })),
  mc: z.object({ baseline: mcScenario, adverse: mcScenario, severe: mcScenario }),
  mc_meta: z.object({ n_sims: num, loans_simulated: num, loans_total: num, scale_factor: num }),
  panel: z.array(z.object({ q: z.string(), n: num, defaults: num, mean_pd: num, fico: num, d_unrate: num, dr: num })),
});

export const ifrs9Schema = z.object({
  ...meta,
  cells: z.array(z.object({ stage: num, grade: z.string(), loans: num, exposure: num, ecl: num, coverage: num })),
  by_stage: z.array(z.object({ stage: num, loans: num, exposure: num, ecl: num, coverage: num })),
  scale: num, total_ecl: num, total_exposure: num, sicr_loans: num,
});

const calRow = z.object({ bin: num, n: num, expected: num, observed: num });
const curve = z.object({ fpr: z.array(num), tpr: z.array(num), ks_gap: z.array(num) });
export const modelsSchema = z.object({
  ...meta,
  pd: z.object({
    scorecard: z.object({ train: stats, valid: stats, test: stats }),
    gbm: z.object({ train: stats, valid: stats, test: stats }),
    methods: z.object({ scorecard: z.string(), gbm: z.string() }),
    optuna: z.object({ valid_auc: num, n_trials: num }),
    best_iteration: num,
    monotone: z.record(z.string(), num),
    calibration: z.object({ gbm: z.array(calRow), scorecard: z.array(calRow) }),
    roc: z.object({ gbm: curve, scorecard: curve }),
    shap: z.array(z.object({ feature: z.string(), mean_abs_shap: num })),
    scorecard_points: z.array(z.object({ feature: z.string(), bin: z.string(), count: num, bad_rate: num, woe: num, coef: num, points: num })),
  }),
  lgd: z.object({
    metrics: z.object({ mae_model: num, mae_grade_benchmark: num, rmse_model: num, rmse_grade_benchmark: num, mean_pred: num, mean_obs: num }),
    n_defaulted: z.record(z.string(), num),
    decile: z.array(z.object({ decile: num, pred: num, obs: num })),
    grade_benchmark: z.record(z.string(), num),
    hist: z.object({ counts: z.array(num), edges: z.array(num) }),
    mean_observed: num, share_with_recovery: num, model_beats_benchmark: z.boolean(),
  }),
  survival: z.object({
    months: z.array(num),
    by_grade: z.record(z.string(), z.object({ n: num, km: z.array(num), predicted: z.array(num) })),
    c_index: num, ph_violations: z.array(z.string()),
  }),
  stability: z.object({
    psi: z.array(z.object({ feature: z.string(), psi: num, status: z.string() })),
    backtest: z.array(z.object({ year: num, split: z.string(), n: num, auc: num, gini: num, ks: num, predicted: num, observed: num })),
    hosmer_lemeshow: z.object({ stat: num, p: num }),
    binomial: z.array(z.object({ band: num, n: num, expected: num, observed: num, p_value: num, reject_5pct: z.boolean() })),
    sensitivity: z.array(z.object({ factor: num, el: num, capital: num })),
  }),
  scored_sample: z.array(z.object({ grade: z.string(), pd: num, lgd: num, el: num, loan_amnt: num, int_rate: num, break_even_apr: num, raroc: num, default: num })),
});

export type Spec = z.infer<typeof specSchema>;
export type Calibrator = Spec["calibrator"];
export type RawInput = z.infer<typeof rawInputSchema>;
export type ParityCase = z.infer<typeof parityCaseSchema>;
export type Kpis = z.infer<typeof kpisSchema>;
export type Portfolio = z.infer<typeof portfolioSchema>;
export type Frontier = z.infer<typeof frontierSchema>;
export type Pricing = z.infer<typeof pricingSchema>;
export type Stress = z.infer<typeof stressSchema>;
export type Ifrs9 = z.infer<typeof ifrs9Schema>;
export type Models = z.infer<typeof modelsSchema>;

export const FILE_SCHEMAS = {
  "pd_gbm.json": dumpSchema,
  "lgd_stage1.json": dumpSchema,
  "lgd_stage2.json": dumpSchema,
  "calibrator.json": calibratorSchema,
  "feature_spec.json": specSchema,
  "parity_cases.json": paritySchema,
  "kpis.json": kpisSchema,
  "portfolio.json": portfolioSchema,
  "frontier.json": frontierSchema,
  "pricing.json": pricingSchema,
  "stress.json": stressSchema,
  "ifrs9.json": ifrs9Schema,
  "models.json": modelsSchema,
} as const;
