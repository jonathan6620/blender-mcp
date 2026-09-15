"""Job lifecycle edge cases without launching Blender."""
from pathlib import Path
from unittest.mock import Mock
import pytest
from test_server_threading import _load_server_class


def job_server(tmp_path, returncode=0, output_exists=False):
    cls,_=_load_server_class();server=cls()
    work=tmp_path/'job';work.mkdir();(work/'render.log').write_text('render log')
    (work/'render.png').write_bytes(b'rendered bytes')
    output=tmp_path/'output.png'
    if output_exists:output.write_bytes(b'keep me')
    proc=Mock();proc.poll.return_value=returncode;proc.returncode=returncode
    server._render_jobs={'one':{'job_id':'one','state':'running','process':proc,
        'work':str(work),'result':str(work/'render.png'),'output_path':str(output),
        'overwrite':False,'started_at':0,'resolution':[64,64]}}
    return server,output


def test_failed_child_never_publishes_output(tmp_path):
    server,output=job_server(tmp_path,returncode=1)
    status=server.get_render_job('one')
    assert status['state']=='failed' and status['exit_code']==1
    assert 'render log' in status['log_tail']
    assert not output.exists()


def test_output_created_after_start_is_preserved(tmp_path):
    server,output=job_server(tmp_path,output_exists=True)
    assert server.get_render_job('one')['state']=='failed'
    assert output.read_bytes()==b'keep me'


def test_completed_job_poll_is_idempotent_and_cleanup_preserves_output(tmp_path):
    server,output=job_server(tmp_path)
    assert server.get_render_job('one')['state']=='completed'
    output.write_bytes(b'changed by user')
    assert server.get_render_job('one')['state']=='completed'
    server.remove_render_job('one')
    assert output.read_bytes()==b'changed by user'
    assert not (tmp_path/'job').exists()


def test_active_job_requires_cancellation_before_removal(tmp_path):
    server,_=job_server(tmp_path,returncode=None)
    with pytest.raises(ValueError,match='Cancel'):
        server.remove_render_job('one')
    assert (tmp_path/'job').exists()
