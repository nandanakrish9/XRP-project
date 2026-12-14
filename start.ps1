Start-Process powershell "-NoExit","-Command","python -m uvicorn app:app --reload"; cd frontend; npm run dev
