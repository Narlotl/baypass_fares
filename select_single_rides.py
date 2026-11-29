import pandas as pd

fare_products_df = pd.read_csv('gtfs/fare_products.txt', usecols=['fare_product_id', 'duration_unit', 'rider_category_id', 'fare_media_id', 'amount'])
fare_products_df = fare_products_df.loc[
    (
        (fare_products_df.rider_category_id == 'adult') |
        fare_products_df.rider_category_id.isna()
    ) &
    (fare_products_df.fare_media_id != 'cash') &
    (fare_products_df.fare_product_id != 'transfer:clipper-interagency')
]
single_ride_df = fare_products_df.loc[fare_products_df.duration_unit.isna()]
single_ride_df = single_ride_df.drop(columns=['duration_unit', 'rider_category_id', 'fare_media_id'])
