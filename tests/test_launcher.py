# -*- coding: utf-8 -*-
#
# Copyright (C) 2021 - 2026 Synopsys, Inc. and ANSYS, Inc. All rights reserved.
# SPDX-License-Identifier: MIT
#
#
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
#
# The above copyright notice and this permission notice shall be included in all
# copies or substantial portions of the Software.
#
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
# SOFTWARE.

import os
import subprocess
from types import SimpleNamespace
from unittest.mock import MagicMock

import grpc
import pytest

from ansys.sherlock.core import launcher
from ansys.sherlock.core.errors import SherlockCannotUsePortError, SherlockConnectionError

SHERLOCK_VERSION_NUMBER = 252
SHERLOCK_LAUNCH_COMMAND = "sherlock launch command"
ANSYS_INSTALL_PATH = "ansys install path"


DEFAULT_CHANNEL_KWARGS = {
    "host": "127.0.0.1",
    "port": 9090,
    "uds_dir": None,
    "uds_id": None,
    "transport_mode": "mtls",
    "certs_dir": None,
}


@pytest.fixture
def clean_awp_root_environment(monkeypatch):
    for key in tuple(os.environ):
        if key.startswith("AWP_ROOT"):
            monkeypatch.delenv(key)


@pytest.fixture
def mock_sherlock_in_path(monkeypatch):
    monkeypatch.setattr(launcher, "_is_sherlock_in_path", lambda _: True)


@pytest.fixture
def mock_base_ansys(monkeypatch):
    mock = MagicMock()
    monkeypatch.setattr(launcher, "_get_base_ansys", mock)
    return mock


@pytest.fixture
def mock_exe_path(monkeypatch):
    mock = MagicMock(
        return_value=(SHERLOCK_LAUNCH_COMMAND, SHERLOCK_VERSION_NUMBER, ANSYS_INSTALL_PATH)
    )
    monkeypatch.setattr(launcher, "_get_sherlock_exe_path", mock)
    return mock


@pytest.fixture
def mock_port_available(monkeypatch):
    mock = MagicMock(return_value=True)
    monkeypatch.setattr(launcher, "_is_port_available", mock)
    return mock


@pytest.fixture
def mock_popen(monkeypatch):
    mock = MagicMock()
    monkeypatch.setattr(subprocess, "Popen", mock)
    return mock


@pytest.fixture
def mock_channel():
    return MagicMock()


@pytest.fixture
def mock_connect_channel(monkeypatch, mock_channel):
    mock = MagicMock(return_value=mock_channel)
    monkeypatch.setattr(launcher, "_connect_grpc_channel", mock)
    return mock


@pytest.fixture
def mock_wait_for_grpc_ready(monkeypatch):
    mock = MagicMock()
    monkeypatch.setattr(launcher, "_wait_for_sherlock_grpc_ready", mock)
    return mock


@pytest.fixture
def mock_common(monkeypatch):
    mock = MagicMock()
    mock.return_value.get_sherlock_info.return_value = None
    # noinspection PyUnresolvedReferences
    monkeypatch.setattr(launcher, "Common", mock)
    return mock


@pytest.fixture
def mock_sherlock(monkeypatch):
    mock = MagicMock()
    # noinspection PyUnresolvedReferences
    monkeypatch.setattr(launcher, "Sherlock", mock)
    return mock


@pytest.fixture
def mock_launch(monkeypatch):
    mock = MagicMock()
    monkeypatch.setattr(launcher, "launch", mock)
    return mock


@pytest.fixture
def mock_connect(monkeypatch):
    mock = MagicMock()
    monkeypatch.setattr(launcher, "connect", mock)
    return mock


class TestInstallDiscovery:
    @pytest.mark.usefixtures("clean_awp_root_environment", "mock_sherlock_in_path")
    def test_get_base_ansys_returns_latest_supported_install(self, monkeypatch):
        monkeypatch.setenv("AWP_ROOT223", "C:\\Program Files\\ANSYS Inc\\v223")
        monkeypatch.setenv("AWP_ROOT222", "C:\\Program Files\\ANSYS Inc\\v222")
        monkeypatch.setenv("AWP_ROOT102", "C:\\Program Files\\ANSYS Inc\\v102")

        assert launcher._get_base_ansys() == (
            "C:\\Program Files\\ANSYS Inc\\v223",
            223,
        )

    @pytest.mark.parametrize(
        ("check_for_sherlock", "expected"),
        [
            pytest.param(True, {"AWP_ROOT222": "_"}, id="sherlock-installed"),
            pytest.param(False, {}, id="sherlock-not-installed"),
        ],
    )
    def test_extract_awp_root_vars_filters_unsupported_versions(self, check_for_sherlock, expected):
        env_vars = {
            "AWP_ROOTDV_DEV": "_",
            "AWP_ROOT1234": "_",
            "AWP_ROOT222": "_",
        }

        result = launcher._extract_awp_root_vars_from_list(env_vars, lambda _: check_for_sherlock)

        assert result == expected

    @pytest.mark.parametrize(
        ("awp_root", "expected_version"),
        [
            pytest.param("AWP_ROOT223", 223, id="valid-root"),
            pytest.param("AWPROOT223", 0, id="invalid-root"),
        ],
    )
    def test_get_ansys_version_from_awp_root(self, awp_root, expected_version):
        assert launcher._get_ansys_version_from_awp_root(awp_root) == expected_version

    @pytest.mark.parametrize(
        ("os_name", "executable_name"),
        [
            pytest.param("nt", "SherlockClient.exe", id="windows"),
            pytest.param("posix", "runSherlock", id="non-windows"),
        ],
    )
    def test_get_sherlock_exe_path_uses_platform_executable(
        self, monkeypatch, mock_base_ansys, os_name, executable_name
    ):
        install_path = "C:\\Program Files\\ANSYS Inc\\v223"
        mock_base_ansys.return_value = (install_path, 223)
        # noinspection PyUnresolvedReferences
        monkeypatch.setattr(launcher, "os", SimpleNamespace(name=os_name, path=os.path))

        sherlock_path, version, ansys_install_path = launcher._get_sherlock_exe_path()

        assert sherlock_path == os.path.join(install_path, "sherlock", executable_name)
        assert version == 223
        assert ansys_install_path == install_path

    @pytest.mark.usefixtures("clean_awp_root_environment", "mock_sherlock_in_path")
    def test_get_base_ansys_returns_requested_release(self, monkeypatch):
        monkeypatch.setenv("AWP_ROOT241", "C:\\Program Files\\ANSYS Inc\\v241")
        monkeypatch.setenv("AWP_ROOT232", "C:\\Program Files\\ANSYS Inc\\v232")

        assert launcher._get_base_ansys(year=2024, release_number=1) == (
            "C:\\Program Files\\ANSYS Inc\\v241",
            241,
        )


class TestVersionParsing:
    def test_extract_sherlock_version_year_returns_last_two_digits(self):
        assert launcher._extract_sherlock_version_year(2024) == 24

    def test_extract_sherlock_version_year_rejects_three_digit_year(self):
        with pytest.raises(ValueError, match="4-digit"):
            launcher._extract_sherlock_version_year(999)

    def test_convert_to_server_version(self):
        assert launcher._convert_to_server_version("2024 R1") == 241

    def test_convert_to_server_version_rejects_two_digit_year(self):
        with pytest.raises(ValueError, match="4-digit"):
            launcher._convert_to_server_version("24 R1")

    def test_convert_to_server_version_rejects_invalid_version(self):
        with pytest.raises(ValueError):
            launcher._convert_to_server_version("INVALID")


@pytest.mark.usefixtures("mock_port_available")
class TestLaunch:
    def test_launch_uses_default_arguments(self, mock_exe_path, mock_popen):
        result = launcher.launch()

        assert result == ANSYS_INSTALL_PATH
        mock_exe_path.assert_called_once_with(year=None, release_number=None)
        mock_popen.assert_called_once()
        command_args = mock_popen.call_args.args[0]
        assert command_args[0] == SHERLOCK_LAUNCH_COMMAND
        assert {
            "-grpcHost=127.0.0.1",
            "-grpcPort=9090",
            "--transport-mode=mtls",
            "--certs-dir=./certs",
        } <= set(command_args)
        assert "-singleProject" not in command_args

    @pytest.mark.usefixtures("mock_exe_path")
    @pytest.mark.parametrize(
        ("launch_kwargs", "expected_arguments"),
        [
            pytest.param(
                {"transport_mode": "insecure"},
                [
                    "--transport-mode=insecure",
                    "-grpcHost=127.0.0.1",
                    "-grpcPort=9090",
                ],
                id="insecure",
            ),
            pytest.param(
                {"certs_dir": "./test_certs"},
                [
                    "--transport-mode=mtls",
                    "-grpcHost=127.0.0.1",
                    "-grpcPort=9090",
                    "--certs-dir=./test_certs",
                ],
                id="mtls",
            ),
            pytest.param(
                {
                    "transport_mode": "uds",
                    "uds_dir": "/tmp/test_uds",
                    "uds_id": "test_id",
                },
                [
                    "--transport-mode=uds",
                    "--uds-dir=/tmp/test_uds",
                    "--uds-id=test_id",
                ],
                id="uds",
            ),
            pytest.param(
                {"transport_mode": "wnua"},
                [
                    "--transport-mode=wnua",
                    "-grpcHost=127.0.0.1",
                    "-grpcPort=9090",
                ],
                id="wnua",
            ),
        ],
    )
    def test_launch_forwards_transport_arguments(
        self, mock_popen, launch_kwargs, expected_arguments
    ):
        result = launcher.launch(**launch_kwargs)

        assert result == ANSYS_INSTALL_PATH
        mock_popen.assert_called_once()
        command_args = mock_popen.call_args.args[0]
        assert command_args[0] == SHERLOCK_LAUNCH_COMMAND
        assert set(expected_arguments) <= set(command_args)

    def test_launch_does_not_start_sherlock_when_port_is_unavailable(
        self, mock_port_available, mock_popen
    ):
        mock_port_available.side_effect = SherlockCannotUsePortError(9090, "Port is in use")

        with pytest.raises(SherlockCannotUsePortError):
            launcher.launch()

        mock_port_available.assert_called_once_with("127.0.0.1", 9090)
        mock_popen.assert_not_called()


@pytest.mark.usefixtures("mock_common")
class TestConnect:
    def test_connect_uses_default_arguments(
        self, mock_connect_channel, mock_wait_for_grpc_ready, mock_sherlock
    ):
        result = launcher.connect()

        mock_connect_channel.assert_called_once_with(**DEFAULT_CHANNEL_KWARGS)
        mock_wait_for_grpc_ready.assert_called_once_with(mock_connect_channel.return_value, 120)
        assert result is mock_sherlock.return_value

    @pytest.mark.parametrize(
        ("connect_kwargs", "expected_overrides"),
        [
            pytest.param(
                {
                    "port": 12345,
                    "transport_mode": "insecure",
                    "host": "123.456.789.0",
                },
                {
                    "host": "123.456.789.0",
                    "port": 12345,
                    "transport_mode": "insecure",
                },
                id="insecure",
            ),
            pytest.param(
                {"certs_dir": "./test_certs"},
                {"certs_dir": "./test_certs"},
                id="mtls",
            ),
            pytest.param(
                {
                    "transport_mode": "uds",
                    "uds_dir": "/tmp/test_uds",
                    "uds_id": "test_id",
                },
                {
                    "transport_mode": "uds",
                    "uds_dir": "/tmp/test_uds",
                    "uds_id": "test_id",
                },
                id="uds",
            ),
        ],
    )
    def test_connect_forwards_transport_arguments(
        self,
        mock_channel,
        mock_connect_channel,
        mock_wait_for_grpc_ready,
        mock_sherlock,
        connect_kwargs,
        expected_overrides,
    ):
        result = launcher.connect(**connect_kwargs)

        expected_channel_kwargs = {**DEFAULT_CHANNEL_KWARGS, **expected_overrides}
        mock_connect_channel.assert_called_once_with(**expected_channel_kwargs)
        mock_wait_for_grpc_ready.assert_called_once_with(mock_channel, 120)
        assert result is mock_sherlock.return_value

    @pytest.mark.usefixtures("mock_wait_for_grpc_ready")
    def test_connect_uses_detected_server_version(
        self, mock_channel, mock_connect_channel, mock_common, mock_sherlock
    ):
        mock_common.return_value.get_sherlock_info.return_value = MagicMock(
            releaseVersion="2025 R2"
        )

        launcher.connect()

        mock_sherlock.assert_called_once_with(channel=mock_channel, server_version=252)

    @pytest.mark.usefixtures("mock_connect_channel", "mock_wait_for_grpc_ready")
    def test_connect_raises_connection_error_when_server_info_fails(
        self, mock_common, mock_sherlock
    ):
        rpc_error = grpc.RpcError()
        rpc_error.details = lambda: "server unavailable"
        mock_common.return_value.get_sherlock_info.side_effect = rpc_error

        with pytest.raises(SherlockConnectionError, match="server unavailable"):
            launcher.connect()

        mock_sherlock.assert_not_called()


class TestLaunchAndConnect:
    def test_launch_and_connect_forwards_connection_options(self, mock_launch, mock_connect):
        sherlock, ansys_install_path = launcher.launch_and_connect(
            host="192.0.2.10",
            port=12345,
            single_project_path="project",
            sherlock_command_args="--example",
            year=2025,
            release_number=2,
            timeout=30,
            transport_mode="mtls",
            certs_dir="custom-certs",
            uds_dir="custom-uds",
            uds_id="custom-id",
        )

        mock_launch.assert_called_once_with(
            host="192.0.2.10",
            port=12345,
            single_project_path="project",
            sherlock_command_args="--example",
            year=2025,
            release_number=2,
            transport_mode="mtls",
            certs_dir="custom-certs",
            uds_dir="custom-uds",
            uds_id="custom-id",
        )
        mock_connect.assert_called_once_with(
            host="192.0.2.10",
            port=12345,
            timeout=30,
            transport_mode="mtls",
            certs_dir="custom-certs",
            uds_dir="custom-uds",
            uds_id="custom-id",
        )
        assert sherlock is mock_connect.return_value
        assert ansys_install_path == mock_launch.return_value

    def test_launch_and_connect_uses_defaults(self, mock_launch, mock_connect):
        launcher.launch_and_connect()

        mock_launch.assert_called_once_with(
            host="127.0.0.1",
            port=9090,
            single_project_path="",
            sherlock_command_args="",
            year=None,
            release_number=None,
            transport_mode="mtls",
            certs_dir=None,
            uds_dir=None,
            uds_id=None,
        )
        mock_connect.assert_called_once_with(
            host="127.0.0.1",
            port=9090,
            timeout=120,
            transport_mode="mtls",
            certs_dir=None,
            uds_dir=None,
            uds_id=None,
        )
