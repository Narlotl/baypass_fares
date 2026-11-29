import pandas as pd

# Get fare areas for routes (used for entries that only have a tap on)
routes_df = pd.read_csv('gtfs/routes.txt', usecols=['base64_url', 'route_id', 'agency_id', 'route_short_name', 'route_long_name', 'network_id'], dtype=str)
routes_df.route_short_name = routes_df.route_short_name.str.lower()
route_long_name_pattern = '/|-|:'
routes_df.route_long_name = routes_df.route_long_name.str.lower().str.replace(route_long_name_pattern, ' ', regex=True).str[:30]

trips_df = pd.read_csv('gtfs/trips.txt', usecols=['base64_url', 'route_id', 'trip_id'], dtype=str)
routes_df = routes_df.merge(trips_df, on=['base64_url', 'route_id'])
del trips_df

stop_times_df = pd.read_csv('gtfs/stop_times.txt', usecols=['base64_url', 'stop_id', 'trip_id'], dtype=str)
stop_times_df = stop_times_df.drop_duplicates(subset=['base64_url', 'trip_id'])
routes_df = routes_df.merge(stop_times_df, on=['base64_url', 'trip_id'])
del stop_times_df

stop_area_df = pd.read_csv('gtfs/stop_areas.txt')
routes_df = routes_df.drop_duplicates(subset=['base64_url', 'route_id'])
routes_df = routes_df.merge(stop_area_df, on=['base64_url', 'stop_id'])
routes_df = routes_df.drop(columns=['trip_id', 'stop_id'])

routes_df.to_csv('routes.csv', index=False)
