"""Tests for network isolation functionality."""

from unittest.mock import patch

import pytest

from wilab.network.commands import CommandError
from wilab.network.isolation import IsolationManager


class TestIsolationManagerInit:
    """Tests for IsolationManager initialization."""
    
    def test_isolation_manager_init(self):
        """Test isolation manager initialization."""
        manager = IsolationManager()
        assert manager._active_subnets == set()
    
    def test_get_active_subnets_empty(self):
        """Test getting active subnets when none exist."""
        manager = IsolationManager()
        assert manager.get_active_subnets() == []


class TestAddNetwork:
    """Tests for adding network isolation rules."""
    
    @patch('wilab.network.isolation.execute_iptables')
    def test_add_first_network(self, mock_iptables):
        """Test adding isolation rules for first network."""
        manager = IsolationManager()
        manager.add_network('192.168.10.0/24')
        
        # No iptables calls for first network (no other networks to isolate from)
        assert mock_iptables.call_count == 0
        assert '192.168.10.0/24' in manager._active_subnets
    
    @patch('wilab.network.isolation.execute_iptables')
    def test_add_second_network(self, mock_iptables):
        """Test adding isolation rules for second network."""
        manager = IsolationManager()
        manager.add_network('192.168.10.0/24')
        manager.add_network('192.168.11.0/24')
        
        # Should create 2 rules: 10->11 and 11->10
        assert mock_iptables.call_count == 2
        
        # Verify blocking calls
        calls = mock_iptables.call_args_list
        assert any('-s' in str(call) and '192.168.10.0/24' in str(call) and '192.168.11.0/24' in str(call) 
                   for call in calls)
        assert any('-s' in str(call) and '192.168.11.0/24' in str(call) and '192.168.10.0/24' in str(call) 
                   for call in calls)
    
    @patch('wilab.network.isolation.execute_iptables')
    def test_add_third_network(self, mock_iptables):
        """Test adding isolation rules for third network."""
        manager = IsolationManager()
        manager.add_network('192.168.10.0/24')
        manager.add_network('192.168.11.0/24')
        mock_iptables.reset_mock()
        
        manager.add_network('192.168.12.0/24')
        
        # Should create 4 rules: 12->10, 10->12, 12->11, 11->12
        assert mock_iptables.call_count == 4
    
    @patch('wilab.network.isolation.execute_iptables')
    def test_add_duplicate_network(self, mock_iptables):
        """Test adding same network twice doesn't create duplicate rules."""
        manager = IsolationManager()
        manager.add_network('192.168.10.0/24')
        manager.add_network('192.168.10.0/24')
        
        # No rules for duplicate
        assert mock_iptables.call_count == 0
    
    @patch('wilab.network.isolation.execute_iptables')
    def test_add_network_iptables_error(self, mock_iptables):
        """NET-2: an iptables error fails the add and leaves no partial rules."""
        manager = IsolationManager()
        manager.add_network('192.168.10.0/24')
        manager.add_network('192.168.11.0/24')
        calls = []

        def iptables(args, **kwargs):
            calls.append(args)
            # Fail on the third rule: two rules were added for 192.168.12.0/24.
            if args[0] == "-A" and len([c for c in calls if c[0] == "-A"]) == 3:
                raise CommandError("iptables failed", returncode=1)
            return ""

        mock_iptables.side_effect = iptables
        with pytest.raises(CommandError):
            manager.add_network('192.168.12.0/24')

        assert '192.168.12.0/24' not in manager._active_subnets
        added = [c[1:] for c in calls if c[0] == "-A"][:2]
        removed = [c[1:] for c in calls if c[0] == "-D"]
        assert sorted(removed) == sorted(added)


class TestRemoveNetwork:
    """Tests for removing network isolation rules."""
    
    @patch('wilab.network.isolation.execute_iptables')
    def test_remove_network(self, mock_iptables):
        """Test removing isolation rules for a network."""
        manager = IsolationManager()
        manager.add_network('192.168.10.0/24')
        manager.add_network('192.168.11.0/24')
        mock_iptables.reset_mock()
        
        manager.remove_network('192.168.10.0/24')
        
        # Should remove 2 rules: 10->11 and 11->10
        assert mock_iptables.call_count == 2
        assert '192.168.10.0/24' not in manager._active_subnets
    
    @patch('wilab.network.isolation.execute_iptables')
    def test_remove_nonexistent_network(self, mock_iptables):
        """Test removing network that wasn't added."""
        manager = IsolationManager()
        manager.remove_network('192.168.10.0/24')
        
        # Should not call iptables
        assert mock_iptables.call_count == 0
    
    @patch('wilab.network.isolation.execute_iptables')
    def test_remove_network_iptables_error(self, mock_iptables):
        """Test that iptables errors during removal are handled gracefully."""
        manager = IsolationManager()
        manager.add_network('192.168.10.0/24')
        manager.add_network('192.168.11.0/24')
        mock_iptables.reset_mock()
        
        # Make iptables fail
        mock_iptables.side_effect = CommandError("Rule not found", returncode=1)
        
        manager.remove_network('192.168.10.0/24')
        
        # Should still remove from tracking
        assert '192.168.10.0/24' not in manager._active_subnets


class TestFlushAll:
    """Tests for flushing all isolation rules."""
    
class TestIptablesRuleFormat:
    """Tests for correct iptables rule formatting."""
    
    @patch('wilab.network.isolation.execute_iptables')
    def test_block_rule_format(self, mock_iptables):
        """Test that blocking rules have correct iptables format."""
        manager = IsolationManager()
        manager.add_network('192.168.10.0/24')
        manager.add_network('192.168.11.0/24')
        
        # Verify rule format: iptables -A FORWARD -s <src> -d <dst> -j DROP
        # (Note: Changed from -I FORWARD 1 to -A FORWARD for safety)
        calls = mock_iptables.call_args_list
        for call in calls:
            args = call[0][0]  # First positional argument (list of args)
            assert '-A' in args  # Append, not insert
            assert 'FORWARD' in args
            assert '-s' in args
            assert '-d' in args
            assert '-j' in args
            assert 'DROP' in args
    
    @patch('wilab.network.isolation.execute_iptables')
    def test_unblock_rule_format(self, mock_iptables):
        """Test that unblocking rules have correct iptables format."""
        manager = IsolationManager()
        manager.add_network('192.168.10.0/24')
        manager.add_network('192.168.11.0/24')
        mock_iptables.reset_mock()
        
        manager.remove_network('192.168.10.0/24')
        
        # Verify rule format: iptables -D FORWARD -s <src> -d <dst> -j DROP
        calls = mock_iptables.call_args_list
        for call in calls:
            args = call[0][0]  # First positional argument (list of args)
            assert '-D' in args
            assert 'FORWARD' in args
            assert '-s' in args
            assert '-d' in args
            assert '-j' in args
            assert 'DROP' in args


class TestAnyPrivateRange:
    """NET-3: isolation does not depend on 192.168.x.x subnets."""

    @pytest.mark.parametrize("subnets", [
        ("10.20.0.0/24", "10.20.1.0/24"),
        ("172.16.5.0/24", "172.16.6.0/24"),
        ("192.168.10.0/24", "192.168.11.0/24"),
    ])
    @patch('wilab.network.isolation.execute_iptables')
    def test_both_directions_are_blocked(self, mock_iptables, subnets):
        manager = IsolationManager()
        for subnet in subnets:
            manager.add_network(subnet)
        rules = [call.args[0] for call in mock_iptables.call_args_list]
        a, b = subnets
        assert ["-A", "FORWARD", "-s", a, "-d", b, "-j", "DROP", "-m", "comment", "--comment", "wilab-isolation"] in rules
        assert ["-A", "FORWARD", "-s", b, "-d", a, "-j", "DROP", "-m", "comment", "--comment", "wilab-isolation"] in rules

    @patch('wilab.network.isolation.execute_iptables')
    def test_verify_repairs_rules_outside_192_168(self, mock_iptables):
        manager = IsolationManager()
        manager.add_network("10.20.0.0/24")
        manager.add_network("10.20.1.0/24")

        def missing_on_check(args, **kwargs):
            if args[0] == "-C":
                raise CommandError("rule missing", returncode=1)
        mock_iptables.side_effect = missing_on_check
        assert manager.verify() == ["isolation 10.20.0.0/24 -> 10.20.1.0/24", "isolation 10.20.1.0/24 -> 10.20.0.0/24"]


class TestRemoveIsStrict:
    """Fable Scan FS-5: a removal that fails is repeated, not forgotten."""

    @patch('wilab.network.isolation.execute_iptables')
    def test_a_lock_failure_keeps_the_subnet_tracked(self, mock_iptables):
        manager = IsolationManager()
        manager.add_network("192.168.10.0/24")
        manager.add_network("192.168.20.0/24")
        mock_iptables.side_effect = CommandError("xtables lock", returncode=4)
        with pytest.raises(CommandError):
            manager.remove_network("192.168.20.0/24")
        assert "192.168.20.0/24" in manager.get_active_subnets()

    @patch('wilab.network.isolation.execute_iptables')
    def test_an_absent_rule_is_not_an_error(self, mock_iptables):
        manager = IsolationManager()
        manager.add_network("192.168.10.0/24")
        manager.add_network("192.168.20.0/24")
        mock_iptables.side_effect = CommandError("Bad rule", returncode=1)
        manager.remove_network("192.168.20.0/24")
        assert manager.get_active_subnets() == ["192.168.10.0/24"]
