"""Chronos-2 fine-tuned by LoRA on the train days, as a model of the backtest.

The model is the pretrained Chronos-2 of the model section
foundation_models.chronos2 of the config, with a LoRA adapter merged into its
weights. The adapter of an experiment is fitted once, before any backtest run,
by the fine-tune command (python -m epf.models.finetune). Experiment H and
experiment Q each have their own adapter, saved under paths.finetuned in

    <model name>/<experiment>/finetuned-ckpt

The backtest fits nothing. On fit the wrapper picks the experiment from the
market time units of the delivery day, 24 per day for H and 96 for Q, and
loads the adapter of that experiment once. A missing adapter folder is
refused. The wrapper never falls back to the pretrained weights.

The forecast is that of chronos2.Chronos2Model, unchanged: the last prices
before the price cut (epf.evaluation.cutoff) as the context, and the 0.5
quantile for each market time unit of D.

The adapter config that the library saves names no revision of the base
model, and peft would load the base model at the branch main. So
load_finetuned loads the base model itself at the pinned revision and
attaches the adapter to it.

torch, chronos and peft are imported inside load_finetuned. Every backtest
command imports this module.

Prices are in EUR/MWh. Tables have a UTC index. Delivery days are in market time.
"""

from collections.abc import Callable
from pathlib import Path

import pandas as pd

from epf.evaluation.cutoff import DayInputs
from epf.models.chronos2 import FAMILY as SOURCE_FAMILY
from epf.models.chronos2 import SOURCE_KEYS, Chronos2Model
from epf.models.zero_shot import CONTEXT, SECTION, units_per_day

FAMILY = "chronos2_ft"
STEPS = "steps"
BATCH = "batch_size"
RATE = "learning_rate"
RANK = "lora_rank"
ALPHA = "lora_alpha"
ENTRY_KEYS = ("family", CONTEXT, STEPS, BATCH, RATE, RANK, ALPHA)
EXPERIMENTS = {24: "H", 96: "Q"}
ADAPTER = "finetuned-ckpt"
COMMAND = "python -m epf.models.finetune"


def whole_above_zero(value: object) -> bool:
    """True for a whole number above 0. A bool is refused, although Python counts it as an int."""
    return isinstance(value, int) and not isinstance(value, bool) and value > 0


def number_above_zero(value: object) -> bool:
    """True for an int or a float above 0. A bool is refused."""
    return isinstance(value, (int, float)) and not isinstance(value, bool) and value > 0


def check_ft_entry(settings: dict, source: dict) -> None:
    """Refuse a config entry or a model section that the wrapper cannot run as written.

    Input: the settings of an entry under models and the section
        foundation_models.chronos2 of the config.
    Raises ValueError with every problem in one line: a missing or an unknown
        key of the entry or of the section, another family, a context length
        that is not a whole number of days above 0, a batch_size that is not
        a mapping with exactly the keys H and Q, each a whole number above 0,
        a step count, rank or alpha that is not a whole number above 0, and a
        learning rate that is not a number above 0.
    """
    source_name = f"{SECTION}.{SOURCE_FAMILY}"
    problems = [f"the key '{key}' is missing" for key in ENTRY_KEYS if key not in settings]
    problems += [f"the key '{key}' is unknown" for key in settings if key not in ENTRY_KEYS]
    problems += [f"the key '{key}' of {source_name} is missing"
                 for key in SOURCE_KEYS if key not in source]
    problems += [f"the key '{key}' of {source_name} is unknown"
                 for key in source if key not in SOURCE_KEYS]
    if "family" in settings and settings["family"] != FAMILY:
        problems.append(f"the family is '{settings['family']}', not '{FAMILY}'")
    if CONTEXT in settings and not whole_above_zero(settings[CONTEXT]):
        problems.append(f"{CONTEXT} must be a whole number of days above 0, "
                        f"not {settings[CONTEXT]!r}")
    for key in (STEPS, RANK, ALPHA):
        if key in settings and not whole_above_zero(settings[key]):
            problems.append(f"{key} must be a whole number above 0, not {settings[key]!r}")
    if RATE in settings and not number_above_zero(settings[RATE]):
        problems.append(f"{RATE} must be a number above 0, not {settings[RATE]!r}")
    if BATCH in settings and not batch_is_valid(settings[BATCH]):
        problems.append(f"{BATCH} must map exactly the experiments {sorted(EXPERIMENTS.values())} "
                        f"to whole numbers above 0, not {settings[BATCH]!r}")
    if problems:
        raise ValueError(f"Entry of the family '{FAMILY}': " + "; ".join(problems) + ".")


def batch_is_valid(batch: object) -> bool:
    """True for a mapping with exactly the keys H and Q, each a whole number above 0."""
    return (isinstance(batch, dict) and set(batch) == set(EXPERIMENTS.values())
            and all(whole_above_zero(size) for size in batch.values()))


def experiment_of(target_index: pd.DatetimeIndex) -> str:
    """Return the experiment of a delivery day: H for hourly units, Q for quarter-hours.

    Input: the market time units of a delivery day in UTC. Their step gives
        the units of a day without a clock change, 24 or 96.
    Raises ValueError for any other number of units per day.
    """
    units = units_per_day(target_index)
    if units not in EXPERIMENTS:
        raise ValueError(f"A day of {units} market time units belongs to no experiment. "
                         f"Known: {EXPERIMENTS}.")
    return EXPERIMENTS[units]


def adapter_folder(root: Path, model_name: str, experiment: str) -> Path:
    """Return the folder of the LoRA adapter of a model entry and an experiment.

    Input: the folder of paths.finetuned, the name of the entry and H or Q.
    """
    return root / model_name / experiment / ADAPTER


def load_finetuned(source: dict, folder: Path, seed: int):
    """Load Chronos-2 at its pinned revision with a LoRA adapter merged into its weights.

    Input: the section foundation_models.chronos2 of the config, the adapter
        folder that the fine-tune command wrote, and the seed of the project.
        A forecast draws no random number, so the seed changes nothing. It is
        set so that every generator of a run is seeded.
    Output: a chronos.Chronos2Pipeline on the device of the section.
    Raises RuntimeError from peft when the keys of the adapter do not fit the
        base model.
    """
    import torch
    from chronos.chronos2 import Chronos2Pipeline
    from chronos.chronos2.model import Chronos2Model as Chronos2Network
    from peft import PeftModel

    torch.manual_seed(seed)
    base = Chronos2Network.from_pretrained(source["model_id"], revision=source["revision"],
                                           device_map=source["device"])
    adapted = PeftModel.from_pretrained(base, str(folder), strict_adapter_check="error")
    return Chronos2Pipeline(model=adapted.merge_and_unload())


class Chronos2FtModel(Chronos2Model):
    """Chronos-2 with a LoRA adapter per experiment, as a model of the backtest."""

    def __init__(self, name: str, settings: dict, source: dict, root: Path, seed: int,
                 load: Callable = load_finetuned):
        """Keep the name, the settings of a config entry and where the weights come from.

        Input: the name of the entry and its settings, the section
            foundation_models.chronos2 of the config, the folder of
            paths.finetuned, the seed of the project, and the function that
            loads a pipeline from an adapter folder. The tests hand over one
            that loads nothing.
        Raises ValueError for an entry or a section that check_ft_entry refuses.
        """
        check_ft_entry(settings, source)
        self.name = name
        self.settings = settings
        self.source = source
        self.root = root
        self.seed = seed
        self.load = load
        self.pipeline = None
        self.pipelines: dict[str, object] = {}

    @property
    def params(self) -> dict:
        """The entry, the model section and the adapter of each experiment, for the results.

        The adapters are relative to paths.finetuned. The backtest reads params
        once for a run of both experiments, so both are named, and the column
        experiment of a results row says which one forecast it.
        """
        adapters = {experiment: f"{self.name}/{experiment}" for experiment in EXPERIMENTS.values()}
        return {**self.settings, **self.source, "adapters": adapters}

    def fit(self, inputs: DayInputs) -> None:
        """Use the fine-tuned pipeline of the experiment of the day. Each is loaded once.

        Raises ValueError when the adapter folder of the experiment is missing.
        """
        experiment = experiment_of(inputs.target_index)
        if experiment not in self.pipelines:
            folder = adapter_folder(self.root, self.name, experiment)
            if not folder.is_dir():
                raise ValueError(f"The model '{self.name}' has no fine-tuned weights for "
                                 f"experiment {experiment}: the folder {folder} is missing. "
                                 f"Run {COMMAND} --model {self.name} --experiment {experiment}.")
            self.pipelines[experiment] = self.load(self.source, folder, self.seed)
        self.pipeline = self.pipelines[experiment]
