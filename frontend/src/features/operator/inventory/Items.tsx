import { Button, Card, Field, Input, Select } from "../../../design-system";
import { useId, useState } from "react";
import { availability } from "../../../shared/workflow";
import { Options } from "../../../shared/components/Options";
import type { OperatorPanelProps } from "../types";
import { ReportEditor } from "./ReportEditor";
import { ItemCard } from "./ItemCard";

import type { Lookup } from "./VehicleLookup";

export function Items(
  props: OperatorPanelProps & { lookup?: Lookup; reportCode?: string },
) {
  const editorId = useId();
  const [code, search] = useState("");
  const [car, vehicle] = useState("");
  const [kind, filter] = useState("");
  const [status, change] = useState("");
  const [adding, add] = useState(false);
  const rows = props.data?.items.filter(
    (i) =>
      (!status || i.status === status) &&
      i.reports.some(
        (x) =>
          x.code.toLowerCase().includes(code.toLowerCase().trim()) &&
          x.vehicle.includes(car.trim()) &&
          (!kind || kind === x.kind),
      ),
  );
  return (
    <section className="grid gap-5">
      <div className="flex flex-wrap items-center gap-3 justify-between">
        <h1 className="text-page font-bold" tabIndex={-1}>
          وسایل پیداشده
        </h1>
        <Button
          onClick={() => add(!adding)}
          aria-expanded={adding}
          aria-controls={editorId}
        >
          {adding ? "انصراف" : "ثبت وسیله"}
        </Button>
      </div>
      {props.reportCode && !adding && (
        <Card>
          <p role="status">
            آخرین گزارش راننده ثبت شد. کد پیگیری <bdi>{props.reportCode}</bdi>
          </p>
        </Card>
      )}
      <div id={editorId} hidden={!adding}>
        {adding && (
          <Card>
            <ReportEditor
              run={props.run}
              lookup={props.lookup}
              disabled={!props.data && !props.lookup}
              done={() => add(false)}
            />
          </Card>
        )}
      </div>
      {props.data && (
        <search
          className="grid grid-cols-[repeat(auto-fit,minmax(min(220px,100%),1fr))] gap-3"
          aria-label="جست‌وجو در وسایل پیداشده"
        >
          <Field label="کد گزارش">
            <Input
              type="search"
              dir="auto"
              placeholder="کد گزارش راننده"
              onChange={(e) => search(e.target.value)}
            />
          </Field>
          <Field label="ماشین یا پلاک">
            <Input
              type="search"
              dir="auto"
              onChange={(e) => vehicle(e.target.value)}
            />
          </Field>
          <Field label="نوع وسیله">
            <Select onChange={(e) => filter(e.target.value)}>
              <option value="">همهٔ وسایل</option>
              <Options />
            </Select>
          </Field>
          <Field label="وضعیت">
            <Select onChange={(e) => change(e.target.value)}>
              <option value="">همهٔ وضعیت‌ها</option>
              <Options values={availability} />
            </Select>
          </Field>
        </search>
      )}
      <p role="status" className={rows?.length === 0 ? undefined : "sr-only"}>
        {rows?.length === 0
          ? "وسیله‌ای پیدا نشد."
          : rows && `${rows.length.toLocaleString("fa-IR")} وسیله`}
      </p>
      {rows?.map((item) => (
        <ItemCard {...props} item={item} key={item.id + ":" + item.status} />
      ))}
    </section>
  );
}
