from fastapi import FastAPI
from pydantic import BaseModel

app = FastAPI()

class Item(BaseModel):
    name: str

items = []

@app.get('/items')
def list_items():
    return items

@app.post('/items')
def create_item(item: Item):
    items.append(item.dict())
    return item

if __name__ == '__main__':
    import uvicorn
    uvicorn.run(app, host='127.0.0.1', port=8000)
