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

from ..core import jetson_variables


def test_module_thor_t4000(monkeypatch):
    # Jetson T4000 reports P-Number p3834-0000 (#956)
    # https://docs.nvidia.com/jetson/archives/r39.2/DeveloperGuide/IN/QuickStart.html
    part_number = '699-13834-0000-000 A.0'
    monkeypatch.setattr(jetson_variables, "get_part_number", lambda: (part_number, 'p3834-0000'))
    hardware = jetson_variables.get_jetson_variables()
    assert hardware['P-Number'] == 'p3834-0000'
    assert hardware['Module'] == 'NVIDIA Jetson Thor T4000'


def test_module_thor_t4000_jetpack():
    # The reporter runs L4T 39.2.2, which must map to JetPack 7.2.2
    assert jetson_variables.NVIDIA_JETPACK.get('39.2.2') == '7.2.2'
# EOF
