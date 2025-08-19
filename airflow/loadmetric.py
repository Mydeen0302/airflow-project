import os
import json 

def loadmetric(metrics):
    base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'mypandas', 'results'))
    file_path = os.path.join(base_dir, 'res1.json')
    with open(file_path, 'w') as f:
        json.dump(metrics, f, indent=4)
