"""The two committed LoRA adapters of chronos2_ft_84 are the ones that the results rows name.

The adapters of experiments H and Q were fitted once on 2026-12-20 and are
committed (DECISIONS entry 147). The sha256 of each adapter file was computed
on 2026-12-21 UTC, before the commit, with Python hashlib. A changed adapter,
or one that git converted on checkout, fails here.
"""

import hashlib

import pytest

import epf.models.chronos2_ft as chronos2_ft
from epf.config import REPO_ROOT, load_config

NAME = "chronos2_ft_84"
# Experiment, file name, size in bytes, sha256.
PINS = [
    ("H", "adapter_model.safetensors", 4854584,
     "798da23c184c133111d1899d6d41095f4e4d3a897f1c6e026a527ff534fde175"),
    ("H", "adapter_config.json", 1362,
     "59f39a173f1c2997d6bc01f5a758517bea1ed01037034778842fecf2ced45f9a"),
    ("Q", "adapter_model.safetensors", 4854584,
     "b1d6dd5a043d7924740fd2b9c8d12926a8b01c1d0d4b195a6b0323dc070de269"),
    ("Q", "adapter_config.json", 1362,
     "30a6f0675b29d7ae3c7923f98ef62bb614b04b984ecab1e64d5b996ba4a053bb"),
]


@pytest.mark.parametrize("experiment, file_name, size, sha256", PINS)
def test_the_committed_adapter_file_has_its_pinned_size_and_sha256(experiment, file_name,
                                                                   size, sha256):
    root = REPO_ROOT / load_config()["paths"]["finetuned"]
    path = chronos2_ft.adapter_folder(root, NAME, experiment) / file_name

    data = path.read_bytes()

    assert len(data) == size
    assert hashlib.sha256(data).hexdigest() == sha256
