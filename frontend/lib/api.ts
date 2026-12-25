import type {
  AuthSession,
  CreateUserPayload,
  CurrentUser,
  UserListItem,
  UsersPage,
  UserDirectoryItem,
  WarehousesPage,
  CreateWarehousePayload,
  Warehouse,
  RegisterPayload
} from "@/types/auth";

import type {
  CreateStockMovementPayload,
  InventoryBalance,
  ProductListItem,
  ProductsPage,
  StockMovement,
} from "@/types/inventory";

import type {
  CreateRequestPayload,
  RequestData,
  RequestDecisionPayload,
  RequestsPage,
} from "@/types/request";

import type {
  CreateTaskPayload,
  TaskData,
  TasksPage,
  UpdateTaskStatusPayload,
} from "@/types/task";

import type { AuditLogsPage } from "@/types/audit-log";

import { request, requestAllPages } from "@/lib/api-core";

export async function login(email: string, password: string): Promise<AuthSession> {
  return request<AuthSession>(
    "/auth/login",
    { method: "POST", body: { email, password } },
    "Не вдалося виконати вхід",
  );
}

export async function register(payload: RegisterPayload): Promise<AuthSession> {
  return request<AuthSession>(
    "/auth/register",
    { method: "POST", body: payload },
    "Не вдалося зареєструватися",
  );
}

export async function getCurrentUser(token: string): Promise<CurrentUser> {
  return request<CurrentUser>("/auth/me", { token }, "Не вдалося отримати дані користувача");
}

export async function getUsers(token: string): Promise<UsersPage> {
  return requestAllPages<UserListItem>("/users", token, "Не вдалося отримати список користувачів");
}

export async function getUserDirectory(token: string): Promise<UserDirectoryItem[]> {
  return request<UserDirectoryItem[]>(
    "/users/directory",
    { token },
    "Не вдалося отримати список виконавців",
  );
}

export async function createUser(
  token: string,
  payload: CreateUserPayload,
): Promise<UserListItem> {
  return request<UserListItem>(
    "/users",
    { method: "POST", token, body: payload },
    "Не вдалося створити користувача",
  );
}

export async function updateUserStatus(
  token: string,
  userId: number,
  isActive: boolean,
): Promise<UserListItem> {
  return request<UserListItem>(
    `/users/${userId}`,
    { method: "PATCH", token, body: { is_active: isActive } },
    "Не вдалося оновити користувача",
  );
}

export async function deleteUser(token: string, userId: number): Promise<void> {
  await request<void>(
    `/users/${userId}`,
    { method: "DELETE", token },
    "Не вдалося видалити користувача",
  );
}

export async function getWarehouses(token: string): Promise<WarehousesPage> {
  return requestAllPages<Warehouse>("/warehouses", token, "Не вдалося отримати список складів");
}

export async function createWarehouse(
  token: string,
  payload: CreateWarehousePayload,
): Promise<Warehouse> {
  return request<Warehouse>(
    "/warehouses",
    { method: "POST", token, body: payload },
    "Не вдалося створити склад",
  );
}

export async function getProducts(token: string): Promise<ProductsPage> {
  return requestAllPages<ProductListItem>("/products", token, "Не вдалося отримати список товарів");
}

export async function getInventoryBalances(
  token: string,
  warehouseId: number,
): Promise<InventoryBalance[]> {
  return request<InventoryBalance[]>(
    `/inventory-balances?warehouse_id=${warehouseId}`,
    { token },
    "Не вдалося отримати залишки",
  );
}

export async function createStockMovement(
  token: string,
  payload: CreateStockMovementPayload,
): Promise<StockMovement> {
  return request<StockMovement>(
    "/stock-movements",
    { method: "POST", token, body: payload },
    "Не вдалося створити рух товару",
  );
}

export async function getRequests(token: string): Promise<RequestsPage> {
  return requestAllPages<RequestsPage["items"][number]>(
    "/requests",
    token,
    "Не вдалося отримати список заявок",
  );
}

export async function createRequest(
  token: string,
  payload: CreateRequestPayload,
): Promise<RequestData> {
  return request<RequestData>(
    "/requests",
    { method: "POST", token, body: payload },
    "Не вдалося створити заявку",
  );
}

export async function decideRequest(
  token: string,
  requestId: number,
  payload: RequestDecisionPayload,
): Promise<RequestData> {
  return request<RequestData>(
    `/requests/${requestId}/decision`,
    { method: "PATCH", token, body: payload },
    "Не вдалося оновити заявку",
  );
}

export async function completeRequest(
  token: string,
  requestId: number,
): Promise<RequestData> {
  return request<RequestData>(
    `/requests/${requestId}/complete`,
    { method: "POST", token },
    "Не вдалося виконати заявку",
  );
}

export async function getTasks(token: string): Promise<TasksPage> {
  return requestAllPages<TasksPage["items"][number]>("/tasks", token, "Не вдалося отримати список задач");
}

export async function createTask(
  token: string,
  payload: CreateTaskPayload,
): Promise<TaskData> {
  return request<TaskData>(
    "/tasks",
    { method: "POST", token, body: payload },
    "Не вдалося створити задачу",
  );
}

export async function updateTaskStatus(
  token: string,
  taskId: number,
  payload: UpdateTaskStatusPayload,
): Promise<TaskData> {
  return request<TaskData>(
    `/tasks/${taskId}/status`,
    { method: "PATCH", token, body: payload },
    "Не вдалося оновити статус задачі",
  );
}

export async function getAuditLogs(token: string): Promise<AuditLogsPage> {
  return request<AuditLogsPage>(
    "/audit-logs?page=1&page_size=100",
    { token },
    "Не вдалося отримати журнал дій",
  );
}
