from fastapi import FastAPI, Query, HTTPException, Form
from fastapi.responses import JSONResponse
from typing import Optional

app = FastAPI()

# Dummy data generator for demonstration purposes
def generate_dummy_data(endpoint: str, division: str, time_range: str):
    # Here you can implement logic to fetch or calculate real data
    return {
        "endpoint": endpoint,
        "division": division,
        "time_range": time_range,
        "value": 123  # dummy numeric value; in production, replace with actual data
    }

@app.get("/get_in")
async def get_in(division: str = Query(...), time_range: str = Query(...)):
    data = generate_dummy_data("get_in", division, time_range)
    return JSONResponse(content=data, status_code=200)

@app.get("/get_out")
async def get_out(division: str = Query(...), time_range: str = Query(...)):
    data = generate_dummy_data("get_out", division, time_range)
    return JSONResponse(content=data, status_code=200)

@app.get("/get_movement")
async def get_movement(division: str = Query(...), time_range: str = Query(...)):
    data = generate_dummy_data("get_movement", division, time_range)
    return JSONResponse(content=data, status_code=200)

@app.post("/set_reset_count")
async def set_reset_count(division: str = Form(...), time_range: str = Form(...)):
    # In a real implementation, reset the count in your datastore here.
    # For now, we'll simulate success.
    return JSONResponse(content={
        "message": "Count reset successfully.",
        "division": division,
        "time_range": time_range
    }, status_code=200)

if __name__ == '__main__':
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=5000)
