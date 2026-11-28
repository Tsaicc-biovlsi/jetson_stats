# -*- coding: UTF-8 -*-
# This file is part of the jetson_stats package (https://github.com/rbonghi/jetson_stats or http://rnext.it).
# Copyright (c) 2019-2026 Raffaello Bonghi.
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU Affero General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU Affero General Public License for more details.
#
# You should have received a copy of the GNU Affero General Public License
# along with this program. If not, see <http://www.gnu.org/licenses/>.

import sys
import types

import pytest

from ..core import gpu


class FakeNVML(types.ModuleType):
    """Minimal pynvml stand-in: init fails / reports 0 devices until ready."""

    def __init__(self):
        super().__init__('pynvml')
        self.ready = False
        self.init_calls = 0

    def nvmlInit(self):
        self.init_calls += 1
        if not self.ready:
            raise RuntimeError("NVML Shared Library Not Found")

    def nvmlDeviceGetCount(self):
        return 1

    def nvmlShutdown(self):
        pass


class FakeClock(object):
    def __init__(self):
        self.now = 100.0

    def monotonic(self):
        return self.now


@pytest.fixture
def thor(monkeypatch):
    nvml = FakeNVML()
    clock = FakeClock()
    monkeypatch.setitem(sys.modules, 'pynvml', nvml)
    monkeypatch.setattr(gpu, 'time', clock)
    monkeypatch.setattr(gpu, 'NVML_AVAILABLE', True)
    monkeypatch.setattr(gpu, 'is_thor', lambda: True)
    monkeypatch.setattr(gpu, 'check_jetpack_version', lambda: True)
    # Thor's gpu-gpc-0 is not a legacy nvgpu devfreq node
    monkeypatch.setattr(gpu, 'find_igpu', lambda path: {})
    monkeypatch.setattr(gpu, 'find_dgpu', lambda: {})
    monkeypatch.setattr(gpu, 'nvml_read_gpu_status', lambda: {'gpu': {'type': 'integrated'}})
    return nvml, clock


def test_thor_nvml_ready_at_start(thor):
    nvml, _ = thor
    nvml.ready = True
    service = gpu.GPUService()
    assert service._use_nvml
    assert not service._nvml_retry
    assert service.get_status() == {'gpu': {'type': 'integrated'}}


def test_thor_recovers_when_nvml_becomes_ready(thor):
    # Issue #950: jtop.service started before NVML was usable
    nvml, clock = thor
    service = gpu.GPUService()
    assert not service._use_nvml
    assert service._nvml_retry
    assert service.get_status() == {}
    # NVML becomes ready, but the re-probe is rate limited
    nvml.ready = True
    calls = nvml.init_calls
    clock.now += gpu.NVML_RETRY_INTERVAL / 2
    assert service.get_status() == {}
    assert nvml.init_calls == calls
    clock.now += gpu.NVML_RETRY_INTERVAL
    assert service.get_status() == {'gpu': {'type': 'integrated'}}
    assert service._use_nvml
    assert not service._nvml_retry


def test_retry_stops_probing_once_switched(thor):
    nvml, clock = thor
    service = gpu.GPUService()
    nvml.ready = True
    clock.now += gpu.NVML_RETRY_INTERVAL
    service.get_status()
    calls = nvml.init_calls
    for _ in range(3):
        clock.now += gpu.NVML_RETRY_INTERVAL
        service.get_status()
    assert nvml.init_calls == calls


def test_no_retry_without_nvml(monkeypatch, thor):
    # Pre-JetPack 7, or pynvml not installed: nothing to retry
    monkeypatch.setattr(gpu, 'check_jetpack_version', lambda: False)
    service = gpu.GPUService()
    assert not service._nvml_retry
    assert service.get_status() == {}


def test_no_retry_when_sysfs_gpu_found(monkeypatch, thor):
    nvml, clock = thor
    monkeypatch.setattr(gpu, 'is_thor', lambda: False)
    service = gpu.GPUService()
    assert service._nvml_retry
    # The nvgpu devfreq node shows up late: sysfs wins and NVML retry stops
    igpu = {'gpu': {'type': 'integrated', 'path': '/nonexistent', 'frq_path': '/nonexistent'}}
    monkeypatch.setattr(service, '_probe_sysfs_igpu', lambda: igpu)
    monkeypatch.setattr(gpu.os.path, 'isdir', lambda path: True)
    monkeypatch.setattr(gpu, 'igpu_read_status', lambda path: {})
    monkeypatch.setattr(gpu, 'igpu_read_freq', lambda path: {})
    nvml.ready = True
    clock.now += gpu.NVML_RETRY_INTERVAL
    status = service.get_status()
    assert not service._use_nvml
    assert not service._nvml_retry
    assert status['gpu']['type'] == 'integrated'
