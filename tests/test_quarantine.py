# test_quarantine.py
def test_quarantine_manager():
    from etl_pipeline.quarantine import QuarantineManager
    import pandas as pd

    mgr = QuarantineManager()
    df = pd.DataFrame({"a": [1, 2, 3]})
    mgr.reject(df, "test reason")
    q_df = mgr.get_quarantine_df()
    assert len(q_df) == 3
    assert "_quarantine_reason" in q_df.columns
    assert q_df["_quarantine_reason"].iloc[0] == "test reason"


def test_quarantine_transformers_and_persistence(tmp_path):
    from etl_pipeline.quarantine import QuarantineManager
    from etl_pipeline.transformers import QuarantineDuplicateRemover, QuarantineNullHandler
    import pandas as pd
    manager = QuarantineManager()
    source = pd.DataFrame({"id": [1, 1, None], "value": [1, 2, 3]})
    clean = QuarantineNullHandler(manager, ["id"]).transform(source)
    clean = QuarantineDuplicateRemover(manager, ["id"]).transform(clean)
    path = tmp_path / "q" / "rejected.csv"
    manager.save_quarantine(str(path))
    assert clean["id"].tolist() == [1.0]
    assert len(pd.read_csv(path)) == 2
