import pandas as pd

# Get stops
stops_df = pd.read_csv('gtfs/stops.txt', usecols=['base64_url', 'stop_id', 'stop_name', 'stop_lat', 'stop_lon'], dtype={'base64_url': str, 'stop_id': str, 'stop_name': str, 'stop_lat': float, 'stop_lon': float})
# Filter to bounds of MTC governing area
stops_df = stops_df.loc[
    (stops_df.stop_lat <= 38.86430507800003) &
    (stops_df.stop_lat >= 36.892980969000064) &
    (stops_df.stop_lon <= -121.20819089799993) &
    (stops_df.stop_lon >= -123.63251046299996)
]

# Get first trip_id for each stop
stop_times_df = pd.read_csv('gtfs/stop_times.txt', usecols=['base64_url', 'stop_id', 'trip_id'], dtype=str)
stop_times_df = stop_times_df.drop_duplicates(subset=['base64_url', 'stop_id', 'trip_id'])
stops_df = stops_df.merge(stop_times_df, on=['base64_url', 'stop_id'])
del stop_times_df
stops_df = stops_df.drop(columns=['stop_lat', 'stop_lon'])

# Match networks to trips
trips_df = pd.read_csv('gtfs/trips.txt', usecols=['base64_url', 'trip_id', 'route_id'], dtype=str)
routes_df = pd.read_csv('gtfs/routes.txt', usecols=['base64_url', 'route_id', 'network_id', 'agency_id'], dtype=str)
routes_df = routes_df.loc[routes_df.network_id.notnull()]
trips_df = trips_df.merge(routes_df, on=['base64_url', 'route_id'])
del routes_df
trips_df = trips_df.drop(columns='route_id')

# Match networks to stops
stops_df = stops_df.merge(trips_df, on=['base64_url', 'trip_id'])
del trips_df
stops_df = stops_df.drop(columns='trip_id')
stops_df = stops_df.drop_duplicates(subset=['base64_url', 'stop_id', 'network_id'])

# Match stop areas to stops
stop_areas_df = pd.read_csv('gtfs/stop_areas.txt', dtype=str)
stops_df = stops_df.merge(stop_areas_df, on=['base64_url', 'stop_id'])
del stop_areas_df

stops_df.to_csv('stops.csv', index=False)
