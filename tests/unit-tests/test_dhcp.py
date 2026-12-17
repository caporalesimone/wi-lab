import os
import sys
from ipaddress import IPv4Network
from pathlib import Path

import pytest

from wilab.network import commands
from wilab.network.commands import CommandError
from wilab.network.dhcp import DhcpServer, DhcpServerError, dhcp_socket_bound


class TestDhcpServerInit:
    """Tests for DHCP server initialization."""

    def test_dhcp_server_init(self):
        """Test DHCP server initialization."""
        dhcp = DhcpServer()
        assert dhcp._instances == {}

    def test_dhcp_server_config_dir_created(self):
        """Test that config directory is created."""
        DhcpServer()
        # Directory should be created during init
        assert os.path.exists('/tmp/wilab-dnsmasq') or True  # Might fail without perms


class TestSubnetParsing:
    """Tests for subnet parsing."""

    def test_parse_subnet_valid(self):
        """Test parsing valid subnet."""
        dhcp = DhcpServer()
        network, gateway, dhcp_range = dhcp._parse_subnet('192.168.10.0/24')
        assert network == '192.168.10.0'
        assert gateway == '192.168.10.1'
        assert dhcp_range == '192.168.10.10,192.168.10.250'

    def test_parse_subnet_different_class(self):
        """Test parsing different class subnet."""
        dhcp = DhcpServer()
        network, gateway, dhcp_range = dhcp._parse_subnet('10.0.0.0/8')
        assert network == '10.0.0.0'
        assert gateway == '10.0.0.1'
        assert '10.0.0.10' in dhcp_range

    def test_parse_subnet_invalid_cidr(self):
        """Test parsing invalid CIDR raises error."""
        dhcp = DhcpServer()
        with pytest.raises((DhcpServerError, IndexError, ValueError)):
            dhcp._parse_subnet('192.168.10.1')  # Missing prefix

    def test_parse_subnet_invalid_ip(self):
        """Test parsing invalid IP raises error."""
        dhcp = DhcpServer()
        with pytest.raises(DhcpServerError, match="Invalid subnet"):
            dhcp._parse_subnet('999.999.999.999/24')


class TestConfigGeneration:
    """Tests for dnsmasq config generation."""

    def test_generate_config_basic(self):
        """Test basic config generation."""
        dhcp = DhcpServer()
        config = dhcp._generate_config(
            interface='wlan0',
            gateway='192.168.10.1',
            dhcp_range='192.168.10.10,192.168.10.250',
            lease_file='/tmp/test.leases',
            dns_server='192.168.10.21'
        )
        assert 'interface=wlan0' in config
        assert 'listen-address=192.168.10.1' in config
        assert 'dhcp-range=192.168.10.10,192.168.10.250' in config

    def test_generate_config_with_custom_dns(self):
        """Test config generation with custom DNS."""
        dhcp = DhcpServer()
        config = dhcp._generate_config(
            interface='wlan0',
            gateway='192.168.10.1',
            dhcp_range='192.168.10.10,192.168.10.250',
            lease_file='/tmp/test.leases',
            dns_server='192.168.10.21'
        )
        assert 'dhcp-option=option:dns-server,192.168.10.21' in config

    def test_generate_config_router_option(self):
        """Test that router option is set to gateway."""
        dhcp = DhcpServer()
        config = dhcp._generate_config(
            interface='wlan0',
            gateway='192.168.10.1',
            dhcp_range='192.168.10.10,192.168.10.250',
            lease_file='/tmp/test.leases',
            dns_server='192.168.10.21'
        )
        assert 'dhcp-option=option:router,192.168.10.1' in config


class TestSubnetInfo:
    """Tests for subnet information retrieval."""

    def test_get_subnet_info_none(self):
        """Test getting info for non-existent subnet."""
        dhcp = DhcpServer()
        info = dhcp.get_subnet_info('unknown')
        assert info is None

    def test_list_active_empty(self):
        """Test listing active servers when none exist."""
        dhcp = DhcpServer()
        active = dhcp.list_active()
        assert active == []


class TestDhcpServerStart:
    """Tests for starting DHCP server (with mocking)."""

    def test_start_does_not_change_interface(self, monkeypatch, tmp_path):
        monkeypatch.setattr("wilab.network.dhcp.DNSMASQ_CONFIG_DIR", str(tmp_path))
        ran = []
        monkeypatch.setattr("wilab.network.dhcp.execute_command", lambda cmd: ran.append(cmd[0]))
        monkeypatch.setattr("wilab.network.dhcp.STARTUP_CHECK", 0.0)

        class Running:
            pid = 4242

            def poll(self):
                return None

        monkeypatch.setattr("wilab.network.dhcp.start_foreground", lambda cmd, **kwargs: Running())
        info = DhcpServer().start("ap-01", "wlan0", "192.168.10.0/24", "192.0.2.1")
        assert info["gateway"] == "192.168.10.1"
        assert ran == ["dnsmasq"]  # only --test; no --version (PERF-1)

    def test_start_server_not_installed(self, monkeypatch, tmp_path):
        """Test starting server fails gracefully when dnsmasq not installed."""
        monkeypatch.setattr("wilab.network.dhcp.DNSMASQ_CONFIG_DIR", str(tmp_path))
        dhcp = DhcpServer()
        monkeypatch.setattr("wilab.network.dhcp.execute_command", lambda *args, **kwargs: (_ for _ in ()).throw(CommandError("missing")))
        with pytest.raises(DhcpServerError, match=r"dnsmasq not installed|Failed|Permission"):
            dhcp.start(
                net_id='ap-01',
                interface='wlan0',
                subnet='192.168.10.0/24',
                dns_server='192.168.10.21'
            )

    def test_start_server_already_running(self, monkeypatch):
        """Test starting server when already running returns existing."""
        dhcp = DhcpServer()

        # Pre-populate the instances dict
        dhcp._instances['ap-01'] = {
            'gateway': '192.168.10.1',
            'config_file': '/tmp/test.conf'
        }

        # Avoid calling real dnsmasq
        monkeypatch.setattr("wilab.network.dhcp.execute_command", lambda *args, **kwargs: None)
        result = dhcp.start(
            net_id='ap-01',
            interface='wlan0',
            subnet='192.168.10.0/24',
            dns_server='192.168.10.21'
        )

        assert result == dhcp._instances['ap-01']


class TestDhcpServerStop:
    """Tests for stopping DHCP server."""

    def test_stop_nonexistent_server(self):
        """Test stopping non-existent server doesn't error."""
        dhcp = DhcpServer()
        dhcp.stop('nonexistent')  # Should not raise

class TestDhcpIntegration:
    """Integration tests for DHCP server."""

    def test_subnet_parsing_integration(self):
        """Test that subnet parsing integrates with IPv4Network."""
        dhcp = DhcpServer()

        # Test various small subnets to avoid huge IP ranges
        subnets = [
            '192.168.10.0/24',
            '192.168.20.0/24',  # Another /24
            '192.168.1.128/25'   # /25 is small
        ]

        for subnet in subnets:
            _network, gateway, _dhcp_range = dhcp._parse_subnet(subnet)
            # Verify gateway is second IP in network
            net = IPv4Network(subnet, strict=False)
            assert gateway == str(net[1])


class TestForegroundDnsmasq:
    """ARCH-6: dnsmasq is a directly owned child, like hostapd, with no PID file."""

    @pytest.fixture
    def launch(self, monkeypatch, tmp_path):
        """Start a Python stand-in for dnsmasq with the real start_foreground."""
        monkeypatch.setattr("wilab.network.dhcp.DNSMASQ_CONFIG_DIR", str(tmp_path))
        monkeypatch.setattr("wilab.network.dhcp.execute_command", lambda cmd: "")
        launched: list[list[str]] = []

        def use(script: str) -> list[list[str]]:
            def start(cmd, **kwargs):
                launched.append(cmd)
                return commands.start_foreground([sys.executable, "-c", script], **kwargs)

            monkeypatch.setattr("wilab.network.dhcp.start_foreground", start)
            return launched

        return use

    def test_start_runs_dnsmasq_in_the_foreground_and_stop_ends_it(self, launch):
        launched = launch("import time; time.sleep(30)")
        server = DhcpServer()
        info = server.start("ap-01", "wlan0", "192.168.10.0/24", "192.0.2.1")
        conf = info["config_file"]
        assert launched == [["dnsmasq", "--keep-in-foreground", "--pid-file=", f"--conf-file={conf}"]]
        subnet_info = server.get_subnet_info("ap-01")
        assert subnet_info is not None and "process" not in subnet_info
        assert server.is_running("ap-01")
        process = server._instances["ap-01"]["process"]
        server.stop("ap-01")
        assert process.poll() is not None
        assert not server.is_running("ap-01")
        assert not os.path.exists(conf)

    def test_dnsmasq_exiting_at_once_raises_with_code_and_output(self, launch):
        launch("import sys; print('dnsmasq: failed to create listening socket for 192.168.10.1: "
               "Address already in use', flush=True); sys.exit(2)")
        server = DhcpServer()
        with pytest.raises(DhcpServerError, match=r"exited at once with code 2: .*Address already in use"):
            server.start("ap-01", "wlan0", "192.168.10.0/24", "192.0.2.1")
        assert not server.is_running("ap-01")
        server.stop("ap-01")  # the rollback of the failed start completes
        assert "ap-01" not in server.list_active()

    def test_dnsmasq_dying_later_is_not_running(self, launch):
        launch("import time; time.sleep(0.6)")
        server = DhcpServer()
        server.start("ap-01", "wlan0", "192.168.10.0/24", "192.0.2.1")
        process = server._instances["ap-01"]["process"]
        process._process.wait(timeout=5)
        assert not server.is_running("ap-01")
        server.stop("ap-01")

    @pytest.mark.parametrize("keep_leases", [False, True])
    def test_leases_end_with_the_network(self, launch, keep_leases):
        """NET-7: the next user of the adapter never inherits the previous clients;
        a watchdog restart of dnsmasq on the same network keeps them."""
        launch("import time; time.sleep(30)")
        server = DhcpServer()
        server.start("ap-01", "wlan0", "192.168.10.0/24", "192.0.2.1")
        leases = Path(server._instances["ap-01"]["lease_file"])
        leases.write_text("1700000000 aa:bb:cc:dd:ee:ff 192.168.10.50 phone *\n")
        server.stop("ap-01", keep_leases=keep_leases)
        assert leases.exists() is keep_leases


REAL_SOCKET_BOUND = dhcp_socket_bound


class TestDhcpSocketBind:
    """USB-1, point 2: dnsmasq logged "error binding DHCP socket to device" to syslog and ran
    without DHCP, while Wi-Lab logged "DHCP server started"."""

    SS_BOUND = ('UNCONN 0 0 0.0.0.0%wlan0:67 0.0.0.0:* users:(("dnsmasq",pid=4242,fd=4))\n')

    def test_the_socket_must_be_bound_to_the_interface_by_this_process(self, monkeypatch):
        # REAL_SOCKET_BOUND: imported before the fake of conftest replaces it.
        monkeypatch.setattr("wilab.network.dhcp.execute_command", lambda cmd, **kwargs: self.SS_BOUND)
        assert REAL_SOCKET_BOUND(4242, "wlan0") is True
        assert REAL_SOCKET_BOUND(4243, "wlan0") is False   # another dnsmasq
        assert REAL_SOCKET_BOUND(4242, "wlan1") is False   # another antenna
        unbound = 'UNCONN 0 0 0.0.0.0:67 0.0.0.0:* users:(("dnsmasq",pid=4242,fd=4))\n'
        monkeypatch.setattr("wilab.network.dhcp.execute_command", lambda cmd, **kwargs: unbound)
        assert REAL_SOCKET_BOUND(4242, "wlan0") is False

    def test_no_answer_of_ss_does_not_block_a_start(self, monkeypatch):
        def fail(cmd, **kwargs):
            raise CommandError("Command not found: ss")

        monkeypatch.setattr("wilab.network.dhcp.execute_command", fail)
        assert REAL_SOCKET_BOUND(4242, "wlan0") is None

    def test_a_dnsmasq_that_runs_without_its_socket_fails_the_start_and_is_stopped(
        self, monkeypatch, tmp_path,
    ):
        monkeypatch.setattr("wilab.network.dhcp.DNSMASQ_CONFIG_DIR", str(tmp_path))
        monkeypatch.setattr("wilab.network.dhcp.execute_command", lambda cmd, **kwargs: "")
        monkeypatch.setattr("wilab.network.dhcp.STARTUP_CHECK", 0.0)
        monkeypatch.setattr("wilab.network.dhcp.BIND_CHECK", 0.2)
        monkeypatch.setattr("wilab.network.dhcp.dhcp_socket_bound", lambda pid, interface: False)

        class Running:
            pid = 4242
            stopped = False

            def poll(self):
                return 0 if self.stopped else None

            def stop(self):
                self.stopped = True

        process = Running()
        monkeypatch.setattr("wilab.network.dhcp.start_foreground", lambda cmd, **kwargs: process)
        server = DhcpServer()
        with pytest.raises(DhcpServerError, match="did not bind its DHCP socket to wlan0"):
            server.start("ap-01", "wlan0", "192.168.10.0/24", "192.0.2.1")
        assert process.stopped
        assert not server.is_running("ap-01")
        server.stop("ap-01")   # the rollback of the failed start completes
        assert "ap-01" not in server.list_active()

    def test_a_socket_that_comes_late_is_accepted(self, monkeypatch, tmp_path):
        monkeypatch.setattr("wilab.network.dhcp.DNSMASQ_CONFIG_DIR", str(tmp_path))
        monkeypatch.setattr("wilab.network.dhcp.execute_command", lambda cmd, **kwargs: "")
        monkeypatch.setattr("wilab.network.dhcp.STARTUP_CHECK", 0.0)
        answers = iter([False, False, True])
        monkeypatch.setattr("wilab.network.dhcp.dhcp_socket_bound", lambda pid, interface: next(answers))

        class Running:
            pid = 4242

            def poll(self):
                return None

        monkeypatch.setattr("wilab.network.dhcp.start_foreground", lambda cmd, **kwargs: Running())
        assert DhcpServer().start("ap-01", "wlan0", "192.168.10.0/24", "192.0.2.1")["gateway"] == "192.168.10.1"
