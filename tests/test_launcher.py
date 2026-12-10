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
import unittest
from unittest.mock import MagicMock, patch

import pytest

from ansys.sherlock.core import launcher

SHERLOCK_VERSION_NUMBER = 252
SHERLOCK_LAUNCH_COMMAND = "sherlock launch command"
ANSYS_INSTALL_PATH = "ansys install path"


class TestLauncher(unittest.TestCase):
    @patch("os.path.isfile")
    @patch.dict(
        os.environ,
        {
            "AWP_ROOT223": "C:\\Program Files\\ANSYS Inc\\v223",
            "AWP_ROOT222": "C:\\Program Files\\ANSYS Inc\\v222",
            "AWP_ROOT102": "C:\\Program Files\\ANSYS Inc\\v102",
        },
        clear=True,
    )
    def test_base_ansys(self, mock_os_path_isfile):
        mock_os_path_isfile.return_value = True
        self.assertEqual("C:\\Program Files\\ANSYS Inc\\v223", launcher._get_base_ansys()[0])

    def test_extract_env_vars(self):

        mock_env_vars = {"AWP_ROOTDV_DEV": "_", "AWP_ROOT1234": "_", "AWP_ROOT222": "_"}
        env_vars_found = launcher._extract_awp_root_vars_from_list(mock_env_vars, lambda path: True)
        expected_env_vars = {"AWP_ROOT222": "_"}
        assert env_vars_found == expected_env_vars

        # Test the branch where the check_for_sherlock_func returns False,
        # so no environment variables should be found.
        env_vars_found = launcher._extract_awp_root_vars_from_list(
            mock_env_vars, lambda path: False
        )
        expected_env_vars = {}
        assert env_vars_found == expected_env_vars

    def test_get_ansys_version_from_awp_root(self):
        self.assertEqual(223, launcher._get_ansys_version_from_awp_root("AWP_ROOT223"))
        self.assertEqual(0, launcher._get_ansys_version_from_awp_root("AWPROOT223"))

    @patch("ansys.sherlock.core.launcher._get_base_ansys")
    def test_get_sherlock_exe_path(self, mock_get_base_ansys):
        install_path = "C:\\Program Files\\ANSYS Inc\\v223"
        mock_get_base_ansys.return_value = (install_path, 223)
        sherlock_path, version, ansys_install_path = launcher._get_sherlock_exe_path()
        self.assertEqual(
            os.path.join(install_path, "sherlock", "SherlockClient.exe"),
            sherlock_path,
        )
        self.assertEqual(223, version)
        self.assertEqual(install_path, ansys_install_path)

    def test_extract_sherlock_version_year_with_three_digits(self):
        with self.assertRaises(ValueError) as context:
            launcher._extract_sherlock_version_year(999)
        self.assertEqual(str(context.exception), "Year must be a 4-digit integer.")

    def test_extract_sherlock_version_year_with_four_digits(self):
        self.assertEqual(24, launcher._extract_sherlock_version_year(2024))

    @patch("os.path.isfile")
    @patch("ansys.sherlock.core.launcher._extract_sherlock_version_year")
    @patch.dict(
        os.environ,
        {
            "AWP_ROOT241": "C:\\Program Files\\ANSYS Inc\\v241",
            "AWP_ROOT232": "C:\\Program Files\\ANSYS Inc\\v232",
        },
        clear=True,
    )
    def test_get_base_ansys_calls_extract_sherlock_version_year(
        self, mock_extract_year, mock_os_path_isfile
    ):
        mock_extract_year.return_value = 24
        mock_os_path_isfile.return_value = True

        launcher._get_base_ansys(year=2024, release_number=1)

        mock_os_path_isfile.assert_any_call(
            os.path.join("C:\\Program Files\\ANSYS Inc\\v241", "sherlock", "SherlockClient.exe")
        )
        mock_os_path_isfile.assert_any_call(
            os.path.join("C:\\Program Files\\ANSYS Inc\\v232", "sherlock", "SherlockClient.exe")
        )
        mock_extract_year.assert_called_once_with(2024)

    def test_convert_to_server_version(self):
        self.assertEqual(
            241, launcher._convert_to_server_version(sherlock_release_version="2024 R1")
        )

    def test_convert_to_server_version_fails_for_two_digit_year(self):
        try:
            launcher._convert_to_server_version(sherlock_release_version="24 R1")
            self.fail("Expected ValueError to be raised.")
        except ValueError as e:
            self.assertEqual("Year must be a 4-digit integer.", str(e))

    def test_convert_to_server_version_fails_for_invalid_version(self):
        version = "INVALID"
        try:
            launcher._convert_to_server_version(sherlock_release_version=version)
            self.fail("Expected exception to be raised.")
        except Exception as e:
            self.assertEqual(f"invalid literal for int() with base 10: '{version}'", str(e))

    # ----------------------------------------------------------------------------------------
    # Tests: launch_and_connect
    # ----------------------------------------------------------------------------------------
    @patch("ansys.sherlock.core.launcher.connect")
    @patch(
        "ansys.sherlock.core.launcher.launch",
        return_value=(SHERLOCK_LAUNCH_COMMAND, SHERLOCK_VERSION_NUMBER, ANSYS_INSTALL_PATH),
    )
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
        self.assertIs(mock_connect.return_value, sherlock)
        self.assertEqual(mock_launch.return_value, ansys_install_path)

    @patch("ansys.sherlock.core.launcher.connect")
    @patch("ansys.sherlock.core.launcher.launch")
    def test_launch_and_connect_defaults(self, mock_launch, mock_connect):
        result = launcher.launch_and_connect()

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

    @patch("ansys.sherlock.core.launcher._is_port_available")
    @patch("subprocess.Popen")
    @patch(
        "ansys.sherlock.core.launcher._get_sherlock_exe_path",
        return_value=(SHERLOCK_LAUNCH_COMMAND, SHERLOCK_VERSION_NUMBER, ANSYS_INSTALL_PATH),
    )
    def test_launch_defaults(self, mock_exe_path, mock_popen, mock_port_available):
        mock_port_available.return_value = True
        mock_popen.return_value = MagicMock()

        result = launcher.launch()

        self.assertEqual(ANSYS_INSTALL_PATH, result)
        mock_exe_path.assert_called_once_with(year=None, release_number=None)
        mock_popen.assert_called_once()
        args = mock_popen.call_args[0][0]
        self.assertEqual(SHERLOCK_LAUNCH_COMMAND, args[0])
        self.assertIn("-grpcHost=127.0.0.1", args)
        self.assertIn("-grpcPort=9090", args)
        self.assertIn("--transport-mode=mtls", args)
        self.assertIn("--certs-dir=./certs", args)
        self.assertNotIn("-singleProject", args)

    @patch("ansys.sherlock.core.launcher.Sherlock")
    @patch("ansys.sherlock.core.launcher.Common")
    @patch("ansys.sherlock.core.launcher._wait_for_sherlock_grpc_ready")
    @patch("ansys.sherlock.core.launcher._connect_grpc_channel")
    def test_connect_defaults(
        self, mock_connect_channel, mock_wait_ready, mock_common, mock_sherlock
    ):
        mock_common.return_value.get_sherlock_info.return_value = None

        result = launcher.connect()

        mock_connect_channel.assert_called_once_with(
            host="127.0.0.1",
            port=9090,
            transport_mode="mtls",
            certs_dir=None,
            uds_dir=None,
            uds_id=None,
        )
        mock_wait_ready.assert_called_once_with(mock_connect_channel.return_value, 120)
        self.assertIs(mock_sherlock.return_value, result)


@pytest.mark.behavioral
@pytest.mark.requires_sherlock
class TestLauncherTransportModes(unittest.TestCase):
    def setUp(self):
        self.mock_sherlock_info = MagicMock()
        self.mock_sherlock_info.releaseVersion = "2025 R2"
        self.mock_channel = MagicMock()
        self.mock_channel.unary_unary.return_value.return_value = self.mock_sherlock_info

    # ----------------------------------------------------------------------------------------
    # Tests: launch
    # ----------------------------------------------------------------------------------------
    @patch("ansys.sherlock.core.launcher._is_port_available")
    @patch("subprocess.Popen")
    @patch(
        "ansys.sherlock.core.launcher._get_sherlock_exe_path",
        return_value=(SHERLOCK_LAUNCH_COMMAND, SHERLOCK_VERSION_NUMBER, ANSYS_INSTALL_PATH),
    )
    def test_launch_insecure(self, mock_exe_path, mock_popen, mock_port_available):
        mock_port_available.return_value = True
        mock_popen.return_value = MagicMock()

        result = launcher.launch(transport_mode="insecure")

        self.assertEqual("ansys install path", result)
        mock_exe_path.assert_called_once_with(year=None, release_number=None)
        mock_popen.assert_called_once()
        self.assertEqual("sherlock launch command", mock_popen.call_args[0][0][0])
        self.assertIn("--transport-mode=insecure", mock_popen.call_args[0][0])
        self.assertIn("-grpcHost=127.0.0.1", mock_popen.call_args[0][0])
        self.assertIn("-grpcPort=9090", mock_popen.call_args[0][0])

    @patch("ansys.sherlock.core.launcher._is_port_available")
    @patch("subprocess.Popen")
    @patch(
        "ansys.sherlock.core.launcher._get_sherlock_exe_path",
        return_value=(SHERLOCK_LAUNCH_COMMAND, SHERLOCK_VERSION_NUMBER, ANSYS_INSTALL_PATH),
    )
    def test_launch_mtls(self, mock_exe_path, mock_popen, mock_port_available):
        mock_port_available.return_value = True
        mock_popen.return_value = MagicMock()

        certs_dir = "./test_certs"
        result = launcher.launch(certs_dir=certs_dir)

        self.assertEqual("ansys install path", result)
        mock_exe_path.assert_called_once_with(year=None, release_number=None)
        mock_popen.assert_called_once()
        self.assertEqual("sherlock launch command", mock_popen.call_args[0][0][0])
        self.assertIn("--transport-mode=mtls", mock_popen.call_args[0][0])
        self.assertIn("-grpcHost=127.0.0.1", mock_popen.call_args[0][0])
        self.assertIn("-grpcPort=9090", mock_popen.call_args[0][0])
        self.assertIn(f"--certs-dir={certs_dir}", mock_popen.call_args[0][0])

    @patch("ansys.sherlock.core.launcher._is_port_available")
    @patch("subprocess.Popen")
    @patch(
        "ansys.sherlock.core.launcher._get_sherlock_exe_path",
        return_value=(SHERLOCK_LAUNCH_COMMAND, SHERLOCK_VERSION_NUMBER, ANSYS_INSTALL_PATH),
    )
    def test_launch_uds(self, mock_exe_path, mock_popen, mock_port_available):
        mock_port_available.return_value = True
        mock_popen.return_value = MagicMock()

        uds_dir = "/tmp/test_uds"
        uds_id = "test_id"
        result = launcher.launch(
            transport_mode="uds",
            uds_dir=uds_dir,
            uds_id=uds_id,
        )

        self.assertEqual("ansys install path", result)
        mock_exe_path.assert_called_once_with(year=None, release_number=None)
        mock_popen.assert_called_once()
        self.assertEqual("sherlock launch command", mock_popen.call_args[0][0][0])
        self.assertIn("--transport-mode=uds", mock_popen.call_args[0][0])
        self.assertIn(f"--uds-dir={uds_dir}", mock_popen.call_args[0][0])
        self.assertIn(f"--uds-id={uds_id}", mock_popen.call_args[0][0])

    @patch("ansys.sherlock.core.launcher._is_port_available")
    @patch("subprocess.Popen")
    @patch(
        "ansys.sherlock.core.launcher._get_sherlock_exe_path",
        return_value=("sherlock launch command", SHERLOCK_VERSION_NUMBER, ANSYS_INSTALL_PATH),
    )
    def test_launch_wnua(self, mock_exe_path, mock_popen, mock_port_available):
        mock_port_available.return_value = True
        mock_popen.return_value = MagicMock()

        result = launcher.launch(transport_mode="wnua")

        self.assertEqual(ANSYS_INSTALL_PATH, result)
        mock_exe_path.assert_called_once_with(year=None, release_number=None)
        mock_popen.assert_called_once()
        self.assertEqual("sherlock launch command", mock_popen.call_args[0][0][0])
        self.assertIn("--transport-mode=wnua", mock_popen.call_args[0][0])
        self.assertIn("-grpcHost=127.0.0.1", mock_popen.call_args[0][0])
        self.assertIn("-grpcPort=9090", mock_popen.call_args[0][0])

    # ----------------------------------------------------------------------------------------
    # Tests: connect
    # ----------------------------------------------------------------------------------------
    @patch("ansys.sherlock.core.launcher._connect_grpc_channel")
    @patch("ansys.sherlock.core.launcher._wait_for_sherlock_grpc_ready")
    def test_connect_insecure(self, mock_wait_ready, mock_connect_channel):
        mock_connect_channel.return_value = self.mock_channel
        mock_wait_ready.return_value = None

        sherlock = launcher.connect(
            port=12345,
            transport_mode="insecure",
            host="123.456.789.0",
        )

        self.assertIsNotNone(sherlock)
        mock_connect_channel.assert_called_once_with(
            host="123.456.789.0",
            port=12345,
            uds_dir=None,
            uds_id=None,
            transport_mode="insecure",
            certs_dir=None,
        )
        mock_wait_ready.assert_called_once_with(self.mock_channel, 120)

    @patch("ansys.sherlock.core.launcher._connect_grpc_channel")
    @patch("ansys.sherlock.core.launcher._wait_for_sherlock_grpc_ready")
    def test_connect_mtls(self, mock_wait_ready, mock_connect_channel):
        mock_connect_channel.return_value = self.mock_channel
        mock_wait_ready.return_value = None

        certs_dir = "./test_certs"
        sherlock = launcher.connect(certs_dir=certs_dir)

        self.assertIsNotNone(sherlock)
        mock_connect_channel.assert_called_once_with(
            host="127.0.0.1",
            port=9090,
            uds_dir=None,
            uds_id=None,
            transport_mode="mtls",
            certs_dir=certs_dir,
        )
        mock_wait_ready.assert_called_once_with(self.mock_channel, 120)

    @patch("ansys.sherlock.core.launcher._connect_grpc_channel")
    @patch("ansys.sherlock.core.launcher._wait_for_sherlock_grpc_ready")
    def test_connect_uds(self, mock_wait_ready, mock_connect_channel):
        mock_connect_channel.return_value = self.mock_channel
        mock_wait_ready.return_value = None

        uds_dir = "/tmp/test_uds"
        uds_id = "test_id"
        sherlock = launcher.connect(
            transport_mode="uds",
            uds_dir=uds_dir,
            uds_id=uds_id,
        )

        self.assertIsNotNone(sherlock)
        mock_connect_channel.assert_called_once_with(
            host="127.0.0.1",
            port=9090,
            uds_dir=uds_dir,
            uds_id=uds_id,
            transport_mode="uds",
            certs_dir=None,
        )
        mock_wait_ready.assert_called_once_with(self.mock_channel, 120)


if __name__ == "__main__":
    unittest.main()
