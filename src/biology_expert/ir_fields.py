"""Field-level diagnostics for model-authored diagram descriptions."""
def fields(row,path,required,optional=""):
    required=set(required.split())
    allowed=required|set(optional.split())
    if not isinstance(row,dict) or not required<=row.keys()<=allowed:
        received=sorted(row) if isinstance(row,dict) else row
        raise ValueError(f"{path} fields={received!r}; required {sorted(required)}, optional {sorted(allowed-required)}")


def choice(row,path,key,values):
    value=row.get(key)
    if value not in values:
        raise ValueError(f"{path}.{key}={value!r}; allowed values are {list(values)!r}")
