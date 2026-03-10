"""
Testy pro CLI nástroj (app/cli.py)
Testuje exportní a reportovací funkce
"""
import pytest
from click.testing import CliRunner
from app.cli import cli
from app.database import get_db
from app.models import Machine, ProductionLog, Alert
from datetime import datetime, timedelta
import json
import os


@pytest.fixture
def runner():
    """Vytvoří Click test runner"""
    return CliRunner()


@pytest.fixture
def test_db(test_session):
    """Příprava testovací databáze s ukázkovými daty"""
    # Vytvoření testovacího stroje
    machine = Machine(
        name="Test Machine",
        status="active",
        last_maintenance=datetime.utcnow() - timedelta(days=10)
    )
    test_session.add(machine)
    test_session.commit()

    # Vytvoření testovacích logů
    for i in range(5):
        log = ProductionLog(
            machine_id=machine.id,
            temperature=50.0 + i,
            pressure=100.0,
            recorded_at=datetime.utcnow() - timedelta(hours=i)
        )
        test_session.add(log)

    # Vytvoření testovacích alertů
    alert = Alert(
        machine_id=machine.id,
        alert_type="maintenance",
        message="Test alert",
        severity="warning",
        resolved=False,
        created_at=datetime.utcnow()
    )
    test_session.add(alert)
    
    test_session.commit()
    return test_session


class TestExportCommands:
    """Testy pro exportní příkazy"""

    def test_export_machines_csv(self, runner, test_db):
        """Test exportu strojů do CSV"""
        result = runner.invoke(cli, ['export', 'machines', '--format', 'csv'])
        
        assert result.exit_code == 0
        assert 'Exportováno 1 strojů' in result.output
        assert 'machines_export_' in result.output

    def test_export_machines_json(self, runner, test_db):
        """Test exportu strojů do JSON"""
        result = runner.invoke(cli, ['export', 'machines', '--format', 'json'])
        
        assert result.exit_code == 0
        assert 'Exportováno 1 strojů' in result.output
        
        # Ověření validního JSON
        output_file = [line for line in result.output.split('\n') if 'machines_export_' in line][0]
        output_file = output_file.split(': ')[1].strip()
        
        with open(output_file, 'r') as f:
            data = json.load(f)
            assert len(data) == 1
            assert data[0]['name'] == 'Test Machine'

    def test_export_logs_with_limit(self, runner, test_db):
        """Test exportu logů s limitem"""
        result = runner.invoke(cli, ['export', 'logs', '--limit', '3'])
        
        assert result.exit_code == 0
        assert 'Exportováno 3 production logů' in result.output

    def test_export_logs_excel(self, runner, test_db):
        """Test exportu logů do Excel"""
        result = runner.invoke(cli, ['export', 'logs', '--format', 'excel', '--limit', '5'])
        
        assert result.exit_code == 0
        assert 'Exportováno 5 production logů' in result.output
        assert '.xlsx' in result.output

    def test_export_alerts_unresolved_only(self, runner, test_db):
        """Test exportu nevyřešených alertů"""
        result = runner.invoke(cli, ['export', 'alerts', '--unresolved-only'])
        
        assert result.exit_code == 0
        assert 'Exportováno 1 alertů' in result.output


class TestReportCommands:
    """Testy pro reportovací příkazy"""

    def test_report_production_today(self, runner, test_db):
        """Test produkčního reportu za dnes"""
        result = runner.invoke(cli, ['report', 'production', '--days', '1'])
        
        assert result.exit_code == 0
        assert 'Produkční Report' in result.output
        assert 'Test Machine' in result.output

    def test_report_production_last_7_days(self, runner, test_db):
        """Test produkčního reportu za 7 dní"""
        result = runner.invoke(cli, ['report', 'production', '--days', '7'])
        
        assert result.exit_code == 0
        assert 'Produkční Report' in result.output
        assert 'za posledních 7 dní' in result.output

    def test_report_machine_health(self, runner, test_db):
        """Test reportu zdraví strojů"""
        result = runner.invoke(cli, ['report', 'machine-health', '--days', '7'])
        
        assert result.exit_code == 0
        assert 'Report Zdraví Strojů' in result.output
        assert 'Test Machine' in result.output

    def test_report_machine_health_csv_output(self, runner, test_db):
        """Test exportu health reportu do CSV"""
        with runner.isolated_filesystem():
            result = runner.invoke(cli, [
                'report', 
                'machine-health', 
                '--days', '7',
                '--output', 'health_report.csv'
            ])
            
            assert result.exit_code == 0
            assert os.path.exists('health_report.csv')


class TestUtilityCommands:
    """Testy pro pomocné příkazy"""

    def test_status_command(self, runner, test_db):
        """Test příkazu status"""
        result = runner.invoke(cli, ['status'])
        
        assert result.exit_code == 0
        assert 'Systém Status' in result.output
        assert 'Celkem strojů:' in result.output
        assert 'Aktivních strojů:' in result.output

    def test_alerts_list_all(self, runner, test_db):
        """Test výpisu všech alertů"""
        result = runner.invoke(cli, ['alerts-list'])
        
        assert result.exit_code == 0
        assert 'Test alert' in result.output

    def test_alerts_list_by_severity(self, runner, test_db):
        """Test výpisu alertů podle severity"""
        result = runner.invoke(cli, ['alerts-list', '--severity', 'warning'])
        
        assert result.exit_code == 0
        assert 'warning' in result.output.lower()

    def test_alerts_list_unresolved_only(self, runner, test_db):
        """Test výpisu nevyřešených alertů"""
        result = runner.invoke(cli, ['alerts-list', '--unresolved-only'])
        
        assert result.exit_code == 0
        assert 'Nevyřešené' in result.output or 'False' in result.output


class TestErrorHandling:
    """Testy pro chybové stavy"""

    def test_export_invalid_format(self, runner):
        """Test nevalidního formátu"""
        result = runner.invoke(cli, ['export', 'machines', '--format', 'invalid'])
        
        assert result.exit_code != 0

    def test_export_negative_limit(self, runner):
        """Test negativního limitu"""
        result = runner.invoke(cli, ['export', 'logs', '--limit', '-1'])
        
        assert result.exit_code != 0

    def test_report_invalid_days(self, runner):
        """Test nevalidního počtu dní"""
        result = runner.invoke(cli, ['report', 'production', '--days', '0'])
        
        assert result.exit_code != 0


class TestOutputFormats:
    """Testy pro různé výstupní formáty"""

    def test_csv_format_structure(self, runner, test_db):
        """Test struktury CSV výstupu"""
        with runner.isolated_filesystem():
            result = runner.invoke(cli, ['export', 'machines', '--format', 'csv'])
            
            output_file = [line for line in result.output.split('\n') 
                          if 'machines_export_' in line][0]
            output_file = output_file.split(': ')[1].strip()
            
            with open(output_file, 'r') as f:
                content = f.read()
                # Ověření CSV hlavičky
                assert 'name' in content or 'Name' in content
                assert 'status' in content or 'Status' in content

    def test_json_format_structure(self, runner, test_db):
        """Test struktury JSON výstupu"""
        with runner.isolated_filesystem():
            result = runner.invoke(cli, ['export', 'machines', '--format', 'json'])
            
            output_file = [line for line in result.output.split('\n') 
                          if 'machines_export_' in line][0]
            output_file = output_file.split(': ')[1].strip()
            
            with open(output_file, 'r') as f:
                data = json.load(f)
                assert isinstance(data, list)
                if len(data) > 0:
                    assert 'name' in data[0]
                    assert 'status' in data[0]


class TestIntegration:
    """Integrační testy pro komplexní scénáře"""

    def test_full_workflow_export_and_report(self, runner, test_db):
        """Test kompletního workflow: export + report"""
        # Export strojů
        export_result = runner.invoke(cli, ['export', 'machines'])
        assert export_result.exit_code == 0
        
        # Export logů
        logs_result = runner.invoke(cli, ['export', 'logs', '--limit', '10'])
        assert logs_result.exit_code == 0
        
        # Generování reportu
        report_result = runner.invoke(cli, ['report', 'production'])
        assert report_result.exit_code == 0
        
        # Status check
        status_result = runner.invoke(cli, ['status'])
        assert status_result.exit_code == 0

    def test_multiple_exports_different_formats(self, runner, test_db):
        """Test exportu stejných dat do různých formátů"""
        formats = ['csv', 'json', 'excel']
        
        for fmt in formats:
            result = runner.invoke(cli, ['export', 'machines', '--format', fmt])
            assert result.exit_code == 0
            assert f'Exportováno' in result.output
