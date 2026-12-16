import json
import re

from ..Base_handler.base_retailer import BaseRetailerSpider


class RetailerSpider(BaseRetailerSpider):

    name = "afrocm_prod"

    site_id = 1299

    def __init__(self, check_database=1, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.existing_prod = int(check_database)

    # =========================================================
    # CATEGORY PRODUCT ELEMENTS
    # =========================================================

    def get_product_elements(self, response):

        product_element = response.xpath(
            "//div[contains(@class, 'wd-product') and contains(@class, 'product-grid-item')]"
        )
        return product_element

    # ==================================================
    # PRODUCT URL EXTRACTION
    # ==================================================

    def get_product_url(self, response, product):
        url = product.xpath(".//a/@href").get()
        return url

    # =========================================================
    # PRODUCT COUNT
    # =========================================================

    def get_product_count(self, response):

        product_count = response.xpath(
            "//h2[contains(@class, 'gridSection__title')]/text()"
        ).re_first(r"(\d+)")

        return product_count

    # =========================================================
    # NEXT PAGE
    # =========================================================

    def get_next_page(self, response):

        next_page = response.xpath('//link[@rel="next"]/@href').get()
        return next_page

    # =========================================================
    # PRODUCT DETAILS
    # JSON-LD EXTRACTION
    # =========================================================

    def extract_product(self, response):

        title = product_url = product_id = description = brand = price = (
            is_available
        ) = ProductCodeName = ProductCodevalue = rating = ingredients = noof_rating = (
            None
        )

        product_url = response.url
        json_data = response.xpath(
            '//script[@type="application/ld+json"]/text()'
        ).getall()

        for script in json_data:
            try:
                product_data = json.loads(script)
            except json.JSONDecodeError:
                continue

            # Check @graph array
            graph_data = product_data.get("@graph", [])

            for item in graph_data:

                if item.get("@type") != "Product":
                    continue

                # Product details
                title = item.get("name")
                description = item.get("description")
                brand = item.get("brand", {}).get("name")
                product_id = item.get("sku")

                # Product URL
                product_url = item.get("offers", {}).get("url")

                # Price
                offers = item.get("offers", {})
                price = offers.get("price")

                # Availability
                availability = offers.get("availability", "")
                is_available = 1 if "InStock" in availability else 2

                # Product images
                image_data = item.get("image", [])

                image = (
                    image_data[0].get("url")
                    if image_data and isinstance(image_data[0], dict)
                    else None
                )

                multiimages = [
                    img.get("url")
                    for img in image_data
                    if isinstance(img, dict) and img.get("url")
                ]

                multiimages = " | ".join(multiimages) if multiimages else None
                # Product code
                ProductCodeName = "SKU"
                ProductCodevalue = item.get("sku")

                if not description or not description.strip():
                    description = f"{title} - {product_id}"

                ProductCodeName = "SKU"
                ProductCodevalue = product_id

                # print("TITLE:", title)
                # print("PRICE:", price)
                # print("URL:", product_url)
                # print("IMAGE:", image)
                # print("SKU:", product_id)
                # print("ProductCodeName:", ProductCodeName)
                # print("ProductCodevalue:", ProductCodevalue)
                # print("BRAND:", brand)
                # print("RATING:", rating)
                # print("TOTAL RATINGS:", noof_rating)
                # print("DESCRIPTION:", description)
                # print("IS_AVAILABLE:", is_available)
                # print("MULTI IMAGES:", multiimages)
                # print("-" * 80)
                # exit()

                return {
                    "title": title,
                    "price": price,
                    "link": product_url,
                    "image": image,
                    "sku": product_id,
                    "ProductCodeName": ProductCodeName,
                    "ProductCodevalue": ProductCodevalue,
                    "brand": brand,
                    # "rating": rating,
                    # "product_rating": rating,
                    # "product_total_ratings": noof_rating,
                    "description": description,
                    "is_available": is_available,
                    "multiimages": multiimages,
                }

        return None

    # =========================================================
    # EXISTING PRODUCT EXTRACTION
    # =========================================================

    def extract_existing_product(self, response, product, url, sku):

        title = product.xpath(".//h3/text()").get()
        price = product.xpath(".//span[contains(@class,'price')]/text()").get()
        image = product.xpath(".//img/@src").get()
        if not product_url:
            product_url = url
        if not product_id:
            product_id = sku

        return {
            "title": title,
            "price": price,
            "link": product_url,
            "image": image,
            "sku": product_id,
        }
