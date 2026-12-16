from influxdb_client.client.influxdb_client_async import InfluxDBClientAsync

URL = "http://influx.test:8086"


async def query(flux):
    async with InfluxDBClientAsync(url=URL, token="test-key", org="station") as client:
        tables = await client.query_api().query(flux)
    return [{"value": record.get_value()} for table in tables for record in table.records]


async def store(sensor, celsius):
    async with InfluxDBClientAsync(url=URL, token="test-key", org="station") as client:
        await client.write_api().write(bucket="weather", record=f"temperature,sensor={sensor} value={celsius}")
