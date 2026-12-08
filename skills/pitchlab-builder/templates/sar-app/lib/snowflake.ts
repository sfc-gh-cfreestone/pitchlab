import "server-only"
import snowflake from "snowflake-sdk"
import fs from "fs"

const SPCS_TOKEN_PATH = "/snowflake/session/token"

snowflake.configure({ logLevel: "ERROR" })

function getConnection() {
  return snowflake.createConnection({
    accessUrl: `https://${process.env.SNOWFLAKE_HOST}`,
    account: process.env.SNOWFLAKE_ACCOUNT ?? "",
    authenticator: "OAUTH",
    token: fs.readFileSync(SPCS_TOKEN_PATH, "utf8").trim(),
    database: process.env.SNOWFLAKE_DATABASE,
    schema: "APP",
    warehouse: process.env.SNOWFLAKE_WAREHOUSE,
  })
}

export async function querySnowflake(
  sql: string,
  binds: (string | number)[] = []
): Promise<Record<string, unknown>[]> {
  return new Promise((resolve, reject) => {
    const conn = getConnection()
    conn.connect((err) => {
      if (err) return reject(err)
      conn.execute({
        sqlText: sql,
        binds,
        complete: (e, _stmt, rows) => {
          conn.destroy(() => {})
          if (e) return reject(e)
          resolve((rows ?? []) as Record<string, unknown>[])
        },
      })
    })
  })
}
