SOURCE = '''
def dew_point(temperature: float, humidity: float = 0.5):
    """Computed from a formula file."""
    return temperature * humidity
'''
space = {}
exec(SOURCE, space)
dew_point = space["dew_point"]
