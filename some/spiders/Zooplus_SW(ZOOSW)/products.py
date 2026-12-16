import json
import re

from ..Base_handler.base_retailer import BaseRetailerSpider


class RetailerSpider(BaseRetailerSpider):

    name = "zoosw_prod"

    site_id = 805

    def __init__(self, check_database=1, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.existing_prod = int(check_database)

    # =========================================================
    # CATEGORY PRODUCT ELEMENTS
    # =========================================================

    def get_product_elements(self, response):
        json_data = response.xpath(
            '//script[@type="application/ld+json"]/text()'
        ).getall()

        for script in json_data:
            try:
                data = json.loads(script)

                if not isinstance(data, dict):
                    continue

                # if data.get("@type") != "Product":
                #     continue
                product_elements = data.get("@graph", [])
                return product_elements

            except (json.JSONDecodeError, AttributeError, TypeError):
                continue

        return []

    # ==================================================
    # PRODUCT URL EXTRACTION
    # ==================================================

    def get_product_url(self, response, product):
        if product.get("@type") == "Product":
            product_url = product.get("offers", {}).get("url")
            return product_url

    # =========================================================
    # PRODUCT COUNT
    # =========================================================

    def get_product_count(self, response):

        product_count = response.xpath(
            '//strong[contains(@class, "MobileProductListHeader_productCount")]/text()'
        ).re_first(r"sur\s+(\d+)")

        product_count = int(product_count) if product_count else 0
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
                data1 = json.loads(script)
                data = data1.get("@graph", [])

                if not data:
                    continue
                if data.get("@type") != "ProductGroup":
                    continue
                variants = data.get("hasVariant", [])
                for variant in variants:
                    title = variant.get("name")
                    image = variant.get("image", [])
                    if isinstance(image, list):
                        image = image[0] if image else None
                    product_url = variant.get("offers", {}).get("url")
                    product_id = variant.get("sku")
                    if not product_id:
                        product_id = product_url.rstrip("/").split("/")[-1]

                    description = variant.get("description")
                    brand = variant.get("brand", {}).get("name")

                    offers = variant.get("offers", {})
                    if isinstance(offers, list):
                        offers = offers[0] if offers else {}

                    price = offers.get("price")
                    availability = offers.get("availability", "")
                    is_available = 1 if "InStock" in availability else 2

                    ProductCodeName = "SKU"
                    ProductCodevalue = product_id

                    multiimages = response.xpath(
                        '//div[@data-zta="imageSwiper"]'
                        '//div[@data-zta="image-slide"]//img/@src'
                    ).getall()

                    multiimages = " | ".join(multiimages) if multiimages else None

                    ingredients = (
                        response.xpath('//div[@data-zta="productIngredients"]')
                        .xpath("string(.)")
                        .get()
                    )

                    ingredients = " ".join(ingredients.split()) if ingredients else ""

                    if not description or not description.strip():
                        description = f"{title} - {product_id}"

                    ProductCodeName = "gtin13"
                    ProductCodevalue = variant.get("gtin13")

                    print("TITLE:", title)
                    print("PRICE:", price)
                    print("URL:", product_url)
                    print("IMAGE:", image)
                    print("SKU:", product_id)
                    print("ProductCodeName:", ProductCodeName)
                    print("ProductCodevalue:", ProductCodevalue)
                    print("BRAND:", brand)
                    print("RATING:", rating)
                    print("TOTAL RATINGS:", noof_rating)
                    print("DESCRIPTION:", description)
                    print("IS_AVAILABLE:", is_available)
                    print("INGREDIENTS:", ingredients)
                    print("MULTI IMAGES:", multiimages)
                    print("-" * 80)
                    exit()

                    return {
                        "title": title,
                        "price": price,
                        "link": product_url,
                        "image": image,
                        "sku": product_id,
                        "ProductCodeName": ProductCodeName,
                        "ProductCodevalue": ProductCodevalue,
                        "brand": brand,
                        "rating": rating,
                        "product_rating": rating,
                        "product_total_ratings": noof_rating,
                        "description": description,
                        "is_available": is_available,
                        "ingredients": ingredients,
                        # "multiimages": multiimages,
                    }
            except (json.JSONDecodeError, AttributeError, TypeError):
                continue

        return None

    # =========================================================
    # EXISTING PRODUCT EXTRACTION
    # =========================================================

    def extract_existing_product(self, response, product, url, sku):

        # print("EXISTING PRODUCT:", url)
        # print("PRODUCT:", product)
        # exit()
        title = price = image = product_url = product_id = None

        title = product.get("name")
        price = product.get("offers", {}).get("price")
        image = product.get("image")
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
