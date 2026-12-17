import make_lab1


def test_lab1_full_partial_empty(labs, tmp_path, ctx_for, run_checks):
    lab = labs["1.1"]
    dirs = make_lab1.make(tmp_path)
    full, checks = run_checks(lab, ctx_for(lab, workdir=dirs["full"]))
    assert full == 100, checks
    empty, checks = run_checks(lab, ctx_for(lab, workdir=dirs["empty"]))
    assert empty == 0, checks
    part, checks = run_checks(lab, ctx_for(lab, workdir=dirs["partial"]))
    assert 0 < part < 100
    assert not checks["copy_move"]["ok"] and "mv" in checks["copy_move"]["message"]
    assert "абсолютный путь" in checks["found"]["message"]
    assert checks["answers"]["points"] == 14
    assert checks["tree"]["ok"] and checks["applog"]["ok"] and checks["hidden"]["ok"]


def test_lab1_missing_dir_message(labs, tmp_path, ctx_for, run_checks):
    lab = labs["1.1"]
    _, checks = run_checks(lab, ctx_for(lab, workdir=tmp_path / "nope"))
    assert "docs/" in checks["tree"]["message"] and "Нужны папки" in checks["tree"]["message"]
