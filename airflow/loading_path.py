import os 
def  loading_path():
    base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'mypandas', 'dataset'))
    data_csv_path = os.path.join(base_dir, 'data.csv')
    timeliness_csv_path = os.path.join(base_dir, 'timeliness_data.csv')
    return [data_csv_path,timeliness_csv_path]
