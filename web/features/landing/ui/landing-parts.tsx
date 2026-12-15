import styles from "./landing.module.css";

/** Section kicker and headline. */
export function Heading({ id, kicker, title }: { id: string; kicker: string; title: string }) {
  return (
    <>
      <p className={styles.kicker}>{kicker}</p>
      <h2 className={styles.title} id={id}>{title}</h2>
    </>
  );
}

/** A titled paragraph. */
export function Item({ title, body }: { title: string; body: string }) {
  return (
    <div className={styles.item}>
      <h3>{title}</h3>
      <p>{body}</p>
    </div>
  );
}
