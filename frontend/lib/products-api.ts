import { request } from "@/lib/api-core";

export type Product = {
  id: number;
  sku: string;
  name: string;
  unit: string;
  minimum_stock: string;
  is_active: boolean;
  created_at: string;
};

export type ProductsPage = {
  items: Product[];
  total: number;
  page: number;
  page_size: number;
};

export type CreateProductPayload = {
  sku: string;
  name: string;
  unit: string;
  minimum_stock: number;
};

export const PRODUCTS_PAGE_SIZE = 20;

export async function getProducts(
  token: string,
  search: string,
  page = 1,
): Promise<ProductsPage> {
  const query = new URLSearchParams({
    page: String(page),
    page_size: String(PRODUCTS_PAGE_SIZE),
  });

  if (search.trim()) {
    query.set("search", search.trim());
  }

  return request<ProductsPage>(
    `/products?${query.toString()}`,
    { token },
    "Не вдалося отримати список товарів",
  );
}

export async function createProduct(
  token: string,
  payload: CreateProductPayload,
): Promise<Product> {
  return request<Product>(
    "/products",
    { method: "POST", token, body: payload },
    "Не вдалося створити товар",
  );
}
