"""Start the dashboard with:  streamlit run app.py

Keep this file tiny. On Windows, multiprocessing "spawn" re-imports the entry
script in every worker process, so heavy imports here would slow each worker.
"""
if __name__ == "__main__":
    from ui.dashboard import main

    main()
