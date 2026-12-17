import Link from "next/link";
import type { Blueprint } from "../lib/catalogue";
import styles from "./blueprints.module.css";
import { Cover } from "./cover";

export function BlueprintCard({ item }: { item: Blueprint }) {
  return (
    <li>
      <Link className={styles.card} href={item.href}>
        <Cover item={item} />
        <span className={styles.text}>
          <span className={styles.name}>{item.title}</span>
          <span className={styles.description}>{item.description}</span>
        </span>
      </Link>
    </li>
  );
}
