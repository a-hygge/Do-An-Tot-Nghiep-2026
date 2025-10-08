"""Repository-relative paths. Every script resolves files through this module,
so the repository can be cloned anywhere without editing constants."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

CONFIGS = ROOT / 'configs'
MODELS_YAML = CONFIGS / 'models.yaml'

# --- benchmark data (inputs) -------------------------------------------------
DATA = ROOT / 'data'
TEST_SET = DATA / 'VietCuE_test_247.json'
TRAIN_SET = DATA / 'VietCuE_train_5081.json'
LEXICON = DATA / 'cultural_lexicon_v2.json'       # revised lexicon used for CLC (175 terms)
LEXICON_V1 = DATA / 'cultural_lexicon_166.json'   # original 166-term lexicon (kept for reference)
DUPLICATE_GROUPS = DATA / 'duplicate_groups.json'
CONTROL_DIR = DATA / 'control_250'
CONTROL_SET = CONTROL_DIR / 'control_250.json'
CUE_REWRITE_DIR = DATA / 'cue_rewrite'
HUMAN_DIR = DATA / 'human_annotations'
ANNOTATOR_B = HUMAN_DIR / 'annotator_B.xlsx'
ANNOTATOR_A = HUMAN_DIR / 'excluded' / 'annotator_A.xlsx'

# --- model responses and judge scores (released outputs; scripts write here) --
OUTPUTS = ROOT / 'outputs'
LEADERBOARD = OUTPUTS / 'leaderboard'
RESPONSES = LEADERBOARD / 'responses'          # {model}.json
JUDGE_SCORES = LEADERBOARD / 'judge_scores'    # {model}.json
JUDGE_VALIDATION = OUTPUTS / 'judge_validation'
JUDGE_STABILITY = OUTPUTS / 'judge_stability'
CUE_REWRITE_OUT = OUTPUTS / 'cue_rewrite'      # responses/{version}/{model}.json, judge_scores/...
CONTROL_OUT = OUTPUTS / 'control_250'
LM_MATCH = OUTPUTS / 'lm_match'
FINETUNE_OUT = OUTPUTS / 'finetune'
FEATURES = OUTPUTS / 'features'                # Qwen3-8B PPL / entropy, NER features
CONSTRUCTION_OUT = OUTPUTS / 'construction'    # dedup audit, filter outputs

# --- generated tables and figures ---------------------------------------------
RESULTS = ROOT / 'results'
TABLES = RESULTS / 'tables'
FIGURES = RESULTS / 'figures'
LOGS = ROOT / 'logs'

CUE_VERSIONS = ['v1_original', 'v2_vn_explicit', 'v3_tq_explicit']
