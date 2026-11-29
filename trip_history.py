from re import sub
import pandas as pd
from select_single_rides import single_ride_df, fare_products_df
from agency_map import agency_map
from datetime import datetime
from clipper import history_df

stops_df = pd.read_csv('stops.csv')
stops_df.stop_name = stops_df.stop_name.str.lower().fillna('')
fare_rules_df = pd.read_csv('gtfs/fare_leg_rules.txt', usecols=['base64_url', 'leg_group_id', 'from_area_id', 'to_area_id', 'network_id', 'fare_product_id'])
fare_rules_df = fare_rules_df.loc[fare_rules_df.fare_product_id.isin(single_ride_df.fare_product_id)]
transfers_df = pd.read_csv('gtfs/fare_transfer_rules.txt', usecols=['from_leg_group_id', 'to_leg_group_id', 'duration_limit', 'fare_product_id'])

routes_df = pd.read_csv('routes.csv').astype(str)
route_long_name_pattern = '/|-|:'

def string_contains_in_order(string, search):
    if string == 'nan' or search == 'nan':
        return False
    # Returns whether string contains all characters of search in order
    index = -1
    for char in search:
        index = string.find(char, index + 1)
        if index == -1:
            return False
    return True

def string_contained_in_order(search, string):
    return string_contains_in_order(string, search)

def get_possible_stops(stop_name, agency):
    stop_name = stop_name.lower()
    return stops_df.loc[stops_df.stop_name.apply(string_contains_in_order, args=(stop_name,)) & (stops_df.agency_id == agency)]

def get_stop_ids(stop1, stop2, agency):
    return get_possible_stops(stop1, agency).merge(get_possible_stops(stop2, agency), on='base64_url')

def convert_routes_to_pairs(routes):
    # Deprioritize area_id of "any"
    routes.insert(7, 'area_id_any', routes_df.area_id == 'any')
    routes = routes.sort_values(axis=0, by='area_id_any')
    routes = routes.drop(columns=['agency_id', 'route_short_name', 'route_long_name', 'area_id_any'])
    # Start and end area are equal
    routes.insert(4, 'area_id_y', routes.area_id)
    routes = routes.rename(columns={'area_id': 'area_id_x', 'network_id': 'network_id_x'})
    return routes

def get_areas(stop1, stop2, agency):
    if stop1 == '9999': # Sometimes the tap on isn't recorded right
        if stop2 != 'nan': # Tap-off recorded properly
            stop1 = stop2
        else: # No information about trip
            # Pick first area in agency
            return (convert_routes_to_pairs(routes_df.loc[routes_df.agency_id == agency]), True)

    uncertain = stop1 == stop2
    if stop2 == 'nan' or uncertain:
        # Tap on only (buses), stop is route
        route = sub(route_long_name_pattern, ' ', stop1.lower())
        routes = routes_df.loc[
            (routes_df.agency_id == agency) &
            (
                (routes_df.route_short_name == route) |
                (routes_df.route_long_name.apply(string_contains_in_order, args=(route,))) |
                (routes_df.route_long_name.apply(string_contained_in_order, args=(route,)))
            )
        ]
        if len(routes.index > 0):
            # Matching routes found
            return (convert_routes_to_pairs(routes), uncertain)
        # Entry is a stop, not a route, continue as if tapping on and off
        stop2 = stop1

    uncertain = False
    # Tap on and off (trains, ferries)
    pairs = get_stop_ids(stop1, stop2, agency)
    pairs = pairs.drop(columns=['stop_name_x', 'stop_name_y', 'stop_id_x', 'stop_id_y'])
    pairs = pairs.loc[pairs.network_id_x == pairs.network_id_y]
    pairs = pairs.drop(columns='network_id_y')
    pairs = pairs.drop_duplicates(subset=['area_id_x', 'area_id_y', 'network_id_x'])
    return (pairs, uncertain)

previous_leg_id = ''
previous_start_time = 0
def get_fare(stop1, stop2, start_time, end_time, agency):
    agency_name = agency
    agency = agency_map[agency]

    amount = 0
    uncertain = False

    if stop1 == stop2 and agency == 'BA':
        # Handle BART excursion fare
        # https://www.bart.gov/tickets#:~:text=Excursion%20Fare
        if end_time - start_time > 1800:
            amount = 7.55

    else:
        global previous_start_time
        global previous_leg_id

        pairs, uncertain = get_areas(stop1, stop2, agency)
        if len(pairs.index) == 0:
            # Stop(s) not found
            uncertain = True
            previous_start_time = start_time
            previous_leg_id = ''
        else:
            fare_products = pairs.merge(fare_rules_df, left_on=['base64_url', 'area_id_x', 'area_id_y', 'network_id_x'], right_on=['base64_url', 'from_area_id', 'to_area_id', 'network_id'])
            costs = fare_products.merge(single_ride_df, on='fare_product_id')
            cost = costs.iloc[0]

            # Apply transfer discounts
            delta_time = start_time - previous_start_time
            transfers = transfers_df.loc[(transfers_df.duration_limit <= delta_time) & (transfers_df.from_leg_group_id == previous_leg_id) & (transfers_df.to_leg_group_id == cost.leg_group_id)]
            transfers = transfers.merge(fare_products_df, on='fare_product_id')
            transfers = transfers.drop_duplicates(subset='fare_product_id')

            previous_leg_id = costs.leg_group_id.iloc[0]
            previous_start_time = start_time

            amount = cost.amount - sum(transfers.amount)
            if delta_time <= 7200:
                # Apply Clipper transfer discount
                amount -= 2.85
    amount = max(0, amount)
    return pd.Series([stop1, stop2, start_time, agency_name, amount, uncertain], index=['start', 'end', 'time', 'agency', 'amount', 'uncertain'])

def get_fare_series(series):
    return get_fare(series['START LOCATION'], series['END LOCATION'], parse_time(series['START DATE/TIME']), parse_time(series['END DATE/TIME']), series['OPERATOR'])

def parse_time(time):
    if time == 'nan':
        return -1
    return datetime(
        int(time[6:10]),
        int(time[0:2]),
        int(time[3:5]),
        int(time[11:13]),
        int(time[14:16]),
        int(time[17:]),
    ).timestamp()

history_df = history_df.apply(get_fare_series, axis=1)
print('Calculated total fare: $' + f'{history_df.amount.sum():.2f}')
print('The following trips have an uncertain fare value:')
history_df.loc[history_df.uncertain].apply(lambda trip:
    print(f'Trip on {datetime.fromtimestamp(trip.time).strftime("%a %-m/%-d/%Y, %-I:%M %p")} on {trip.agency} from {trip.start} to {'unknown' if trip.end == "nan" else trip.end} - ${trip.amount:.2f}'),
    axis=1
)
